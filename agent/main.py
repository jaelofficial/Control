from __future__ import annotations

import asyncio
import ctypes
import io
import json
import os
import secrets
import socket
import sys
import time
import uuid
from pathlib import Path
from typing import Literal

import mss
import pyautogui
from fastapi import Depends, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
import pyperclip
from .file_manager import router as file_router
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
def state_directory() -> Path:
    app_data = os.environ.get("APPDATA")
    directory = Path(app_data) / "Control" if app_data else Path.home() / ".control"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def load_or_create_token() -> str:
    """Create one persistent, installation-specific access credential."""
    token_file = state_directory() / "access.token"
    try:
        existing = token_file.read_text(encoding="utf-8").strip()
        if existing:
            return existing
    except FileNotFoundError:
        pass

    token = secrets.token_urlsafe(32)
    token_file.write_text(token, encoding="utf-8")
    if os.name != "nt":
        token_file.chmod(0o600)
    return token


def load_or_create_device_id() -> str:
    """Create a stable identity for this Control installation."""
    identity_file = state_directory() / "device.id"
    try:
        existing = identity_file.read_text(encoding="utf-8").strip()
        if existing:
            return existing
    except FileNotFoundError:
        pass

    device_id = str(uuid.uuid4())
    identity_file.write_text(device_id, encoding="utf-8")
    if os.name != "nt":
        identity_file.chmod(0o600)
    return device_id


TOKEN = os.environ.get("CONTROL_TOKEN") or load_or_create_token()
DEVICE_ID = load_or_create_device_id()
DEVICE_NAME = os.environ.get("COMPUTERNAME") or socket.gethostname()

app = FastAPI(title="Control Agent", version="0.3.0")
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.005

app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


def require_token(x_control_token: str | None = Header(default=None)) -> None:
    if not x_control_token or not secrets.compare_digest(x_control_token, TOKEN):
        raise HTTPException(status_code=401, detail="Invalid or missing access token")


app.include_router(file_router, dependencies=[Depends(require_token)])


class MouseAction(BaseModel):
    action: Literal["move", "down", "up", "click", "double_click", "right_click", "scroll"]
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


def screen_size() -> tuple[int, int]:
    width, height = pyautogui.size()
    return int(width), int(height)


_MONITOR_CACHE: list[dict] = []


def encode_frame(capture, monitor: dict) -> bytes:
    shot = capture.grab(monitor)
    image = Image.frombytes("RGB", shot.size, shot.rgb)
    image.thumbnail((1440, 900), Image.Resampling.BILINEAR)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=52, optimize=False)
    return buffer.getvalue()


def capture_jpeg(monitor_index: int = 0) -> bytes:
    with mss.mss() as capture:
        monitors = capture.monitors[1:]
        if monitor_index < 0 or monitor_index >= len(monitors):
            raise ValueError("Display is no longer available")
        return encode_frame(capture, monitors[monitor_index])


def capture_all_jpegs(monitor_count: int) -> list[bytes]:
    # Reuse one MSS capture session for all displays in each frame cycle.
    with mss.mss() as capture:
        available = capture.monitors[1:]
        return [encode_frame(capture, available[i]) for i in range(min(monitor_count, len(available)))]


def capture_selected_jpegs(monitor_indices: list[int]) -> list[bytes]:
    # Capture only the displays currently requested by the phone.
    with mss.mss() as capture:
        available = capture.monitors[1:]
        return [
            encode_frame(capture, available[index])
            for index in monitor_indices
            if 0 <= index < len(available)
        ]


def perform_mouse(command: dict) -> None:
    monitor_index = int(command.get("monitor", 0))
    monitors = _MONITOR_CACHE
    if monitor_index < 0 or monitor_index >= len(monitors):
        raise ValueError("Display is no longer available")
    monitor = monitors[monitor_index]
    x = monitor["left"] + min(monitor["width"] - 1, max(0, int(float(command.get("x", 0.5)) * monitor["width"])))
    y = monitor["top"] + min(monitor["height"] - 1, max(0, int(float(command.get("y", 0.5)) * monitor["height"])))
    action = command.get("action")
    if sys.platform == "win32":
        user32 = ctypes.windll.user32
        user32.SetCursorPos(x, y)
        flags = {"down": 0x0002, "up": 0x0004, "right_down": 0x0008,
                 "right_up": 0x0010, "wheel": 0x0800}
        if action == "down":
            user32.mouse_event(flags["down"], 0, 0, 0, 0)
        elif action == "up":
            user32.mouse_event(flags["up"], 0, 0, 0, 0)
        elif action == "click":
            user32.mouse_event(flags["down"], 0, 0, 0, 0)
            user32.mouse_event(flags["up"], 0, 0, 0, 0)
        elif action == "double_click":
            for _ in range(2):
                user32.mouse_event(flags["down"], 0, 0, 0, 0)
                user32.mouse_event(flags["up"], 0, 0, 0, 0)
                time.sleep(0.08)
        elif action == "right_click":
            user32.mouse_event(flags["right_down"], 0, 0, 0, 0)
            user32.mouse_event(flags["right_up"], 0, 0, 0, 0)
        elif action == "scroll":
            user32.mouse_event(flags["wheel"], 0, 0, int(command.get("amount", 0)) * 120, 0)
    else:
        if action == "move":
            pyautogui.moveTo(x, y, duration=0)
        elif action == "down":
            pyautogui.moveTo(x, y, duration=0)
            pyautogui.mouseDown()
        elif action == "up":
            pyautogui.moveTo(x, y, duration=0)
            pyautogui.mouseUp()
        elif action == "click":
            pyautogui.click(x, y)
        elif action == "double_click":
            pyautogui.doubleClick(x, y)
        elif action == "right_click":
            pyautogui.rightClick(x, y)
        elif action == "scroll":
            pyautogui.moveTo(x, y, duration=0)
            pyautogui.scroll(int(command.get("amount", 0)))


def perform_keyboard(command: dict) -> None:
    action = command.get("action")
    if action == "type":
        pyautogui.write(str(command.get("text", "")), interval=0.002)
    elif action == "key":
        key = command.get("key", "")
        if key not in pyautogui.KEYBOARD_KEYS:
            raise ValueError("Unsupported key")
        pyautogui.press(key)
    elif action == "hotkey":
        keys = command.get("keys", [])
        if not keys or any(key not in pyautogui.KEYBOARD_KEYS for key in keys):
            raise ValueError("Unsupported shortcut")
        pyautogui.hotkey(*keys)
    else:
        raise ValueError("Unsupported keyboard action")


@app.get("/")
def home():
    return FileResponse(WEB_DIR / "index.html")


def monitor_info() -> list[dict]:
    global _MONITOR_CACHE
    with mss.mss() as capture:
        _MONITOR_CACHE = [
            {"id": index, "width": int(monitor["width"]), "height": int(monitor["height"]),
             "left": int(monitor["left"]), "top": int(monitor["top"])}
            for index, monitor in enumerate(capture.monitors[1:])
        ]
    return _MONITOR_CACHE


@app.get("/api/status", dependencies=[Depends(require_token)])
def status():
    width, height = screen_size()
    return {"online": True, "platform": sys.platform, "device_id": DEVICE_ID,
            "device_name": DEVICE_NAME, "screen": {"width": width, "height": height},
            "monitors": monitor_info()}


@app.get("/api/screen", dependencies=[Depends(require_token)])
def screen():
    return Response(content=capture_jpeg(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.websocket("/ws/remote")
async def remote_socket(websocket: WebSocket):
    await websocket.accept()
    try:
        auth_message = await websocket.receive_json()
    except WebSocketDisconnect:
        return
    supplied_token = auth_message.get("token", "") if isinstance(auth_message, dict) and auth_message.get("type") == "auth" else ""
    if not supplied_token or not secrets.compare_digest(supplied_token, TOKEN):
        await websocket.close(code=1008, reason="Invalid access token")
        return

    width, height = screen_size()
    monitors = monitor_info()
    await websocket.send_text(json.dumps({"type": "ready", "width": width, "height": height,
                                          "monitors": monitors, "fps_target": 15}))

    async def stream_screen():
        loop = asyncio.get_running_loop()
        while True:
            started = loop.time()
            # Keep every detected display updated. The phone UI decides which
            # display is visible; this avoids a display-switch command race.
            cursor_x, cursor_y = pyautogui.position()
            frames = await asyncio.to_thread(capture_all_jpegs, len(monitors))
            for index, frame in enumerate(frames):
                monitor = monitors[index]
                await websocket.send_text(json.dumps({"type": "frame", "monitor": index}))
                await websocket.send_bytes(frame)
                inside = (monitor["left"] <= cursor_x < monitor["left"] + monitor["width"] and
                          monitor["top"] <= cursor_y < monitor["top"] + monitor["height"])
                if inside:
                    normalized_x = (cursor_x - monitor["left"]) / max(1, monitor["width"])
                    normalized_y = (cursor_y - monitor["top"]) / max(1, monitor["height"])
                    await websocket.send_text(json.dumps({
                        "type": "cursor", "monitor": index,
                        "x": max(0.0, min(1.0, normalized_x)),
                        "y": max(0.0, min(1.0, normalized_y)),
                    }))
            delay = max(0, (1 / 15) - (loop.time() - started))
            await asyncio.sleep(delay)

    async def receive_controls():
        while True:
            message = await websocket.receive_json()
            if not isinstance(message, dict):
                continue
            kind = message.get("type")
            try:
                if kind == "mouse":
                    # Mouse input is a short native call on Windows. Avoid creating
                    # a worker-thread task for every pointer movement.
                    perform_mouse(message)
                elif kind == "keyboard":
                    await asyncio.to_thread(perform_keyboard, message)
            except (ValueError, TypeError, KeyError):
                await websocket.send_text(json.dumps({"type": "error", "message": "Unsupported control command"}))

    try:
        await asyncio.gather(stream_screen(), receive_controls())
    except WebSocketDisconnect:
        pass
    except RuntimeError:
        pass


@app.post("/api/mouse", dependencies=[Depends(require_token)])
def mouse(command: MouseAction):
    perform_mouse(command.model_dump())
    return {"ok": True}


@app.post("/api/keyboard", dependencies=[Depends(require_token)])
def keyboard(command: KeyboardAction):
    try:
        perform_keyboard(command.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True}


class ClipboardText(BaseModel):
    text: str = Field(max_length=10000)


@app.get("/api/clipboard", dependencies=[Depends(require_token)])
def get_clipboard():
    try:
        return {"text": pyperclip.paste()}
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Could not read the Windows clipboard") from exc


@app.post("/api/clipboard", dependencies=[Depends(require_token)])
def set_clipboard(payload: ClipboardText):
    try:
        pyperclip.copy(payload.text)
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Could not update the Windows clipboard") from exc
    return {"ok": True}


@app.post("/api/open", dependencies=[Depends(require_token)])
def open_target(target: OpenTarget):
    # Opens a path through its Windows file association; it does not execute shell commands.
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
    # pythonw.exe and Task Scheduler launches have no attached console.
    # The tray menu exposes connection details in that mode.
    if sys.stdout is None:
        return

    hostname = socket.gethostname()
    addresses = sorted({item[4][0] for item in socket.getaddrinfo(hostname, None) if ":" not in item[4][0]})
    print("\n=== CONTROL AGENT ===")
    print(f"Access token: {TOKEN}")
    print("Open one of these addresses on your phone for local-network testing:")
    for address in addresses:
        print(f"  http://{address}:8765")
    print("Stream target: 15 FPS per display (actual rate depends on capture/network speed).")
    print("Keep this token private. Press Ctrl+C to stop the agent.\n")


@app.on_event("startup")
async def announce_agent() -> None:
    print_connection_info()
