from __future__ import annotations

import io
import os
import secrets
import socket
import sys
import time
from pathlib import Path
from typing import Literal

import mss
import pyautogui
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
TOKEN = os.environ.get("CONTROL_TOKEN") or secrets.token_urlsafe(24)

app = FastAPI(title="Control Agent", version="0.1.0")
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.02

app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


def require_token(x_control_token: str | None = Header(default=None)) -> None:
    if not x_control_token or not secrets.compare_digest(x_control_token, TOKEN):
        raise HTTPException(status_code=401, detail="Invalid or missing access token")


class MouseAction(BaseModel):
    action: Literal["move", "click", "double_click", "right_click", "scroll"]
    x: float = Field(default=0, ge=0, le=1)
    y: float = Field(default=0, ge=0, le=1)
    amount: int = Field(default=0, ge=-10, le=10)


class KeyboardAction(BaseModel):
    action: Literal["type", "key", "hotkey"]
    text: str = Field(default="", max_length=2000)
    key: str = Field(default="", max_length=30)
    keys: list[str] = Field(default_factory=list, max_length=5)


class OpenTarget(BaseModel):
    path: str = Field(min_length=1, max_length=2000)


@app.get("/")
def home():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/status")
def status():
    return {"online": True, "platform": sys.platform, "screen": pyautogui.size()._asdict()}


@app.get("/api/screen", dependencies=[Depends(require_token)])
def screen():
    with mss.mss() as capture:
        monitor = capture.monitors[1]
        shot = capture.grab(monitor)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
        image.thumbnail((1600, 1000))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=65, optimize=True)
        return Response(content=buffer.getvalue(), media_type="image/jpeg")


@app.post("/api/mouse", dependencies=[Depends(require_token)])
def mouse(command: MouseAction):
    width, height = pyautogui.size()
    x = min(width - 1, int(command.x * width))
    y = min(height - 1, int(command.y * height))
    if command.action == "move":
        pyautogui.moveTo(x, y, duration=0)
    elif command.action == "click":
        pyautogui.click(x, y)
    elif command.action == "double_click":
        pyautogui.doubleClick(x, y)
    elif command.action == "right_click":
        pyautogui.rightClick(x, y)
    elif command.action == "scroll":
        pyautogui.moveTo(x, y)
        pyautogui.scroll(command.amount)
    return {"ok": True}


@app.post("/api/keyboard", dependencies=[Depends(require_token)])
def keyboard(command: KeyboardAction):
    if command.action == "type":
        pyautogui.write(command.text, interval=0.005)
    elif command.action == "key":
        if command.key not in pyautogui.KEYBOARD_KEYS:
            raise HTTPException(status_code=400, detail="Unsupported key")
        pyautogui.press(command.key)
    elif command.action == "hotkey":
        if not command.keys or any(k not in pyautogui.KEYBOARD_KEYS for k in command.keys):
            raise HTTPException(status_code=400, detail="Unsupported shortcut")
        pyautogui.hotkey(*command.keys)
    return {"ok": True}


@app.post("/api/open", dependencies=[Depends(require_token)])
def open_target(target: OpenTarget):
    # Uses the OS file association; does not invoke a shell or interpret commands.
    path = Path(os.path.expandvars(target.path)).expanduser()
    if not path.exists():
        raise HTTPException(status_code=404, detail="That file or folder does not exist")
    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # type: ignore[attr-defined]
        else:
            raise HTTPException(status_code=501, detail="Opening targets is currently implemented for Windows")
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"Could not open target: {exc}") from exc
    return {"ok": True, "opened": str(path)}


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "The agent encountered an unexpected error"})


def print_connection_info() -> None:
    hostname = socket.gethostname()
    addresses = sorted({item[4][0] for item in socket.getaddrinfo(hostname, None) if ":" not in item[4][0]})
    print("\n=== CONTROL AGENT ===")
    print(f"Access token: {TOKEN}")
    print("Open one of these addresses on your phone (same Wi-Fi):")
    for address in addresses:
        print(f"  http://{address}:8765")
    print("Keep this token private. Press Ctrl+C to stop the agent.\n")


@app.on_event("startup")
async def announce_agent() -> None:
    print_connection_info()
