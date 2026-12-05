from __future__ import annotations

import ctypes
import os
import socket
import sys
import threading
import webbrowser
from pathlib import Path

import pystray
import uvicorn
from PIL import Image, ImageDraw

from .main import DEVICE_ID, DEVICE_NAME, TOKEN, app

HOST = "0.0.0.0"
PORT = 8765
LOCAL_URL = f"http://127.0.0.1:{PORT}"
APP_NAME = "Control"
_MUTEX_NAME = r"Local\Control.RemoteDesktopAgent"
_instance_mutex = None


def acquire_single_instance() -> bool:
    """Keep one Control instance per Windows login session."""
    global _instance_mutex

    if sys.platform != "win32":
        return True

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_bool

    # CreateMutex only sets this error when the named mutex already exists.
    # Clear any stale error from an earlier Windows API call first.
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, _MUTEX_NAME)
    error = ctypes.get_last_error()

    if not handle:
        raise ctypes.WinError(error)

    if error == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return False

    # Keep the handle open for the lifetime of the process. Windows releases
    # the named mutex automatically when this process exits.
    _instance_mutex = handle
    return True


def app_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --background'
    project_root = Path(__file__).resolve().parent.parent
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pythonw}" "{project_root / "run_control.py"}" --background'


def autostart_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
            value, _ = winreg.QueryValueEx(key, APP_NAME)
            return value == app_command()
    except OSError:
        return False


def set_autostart(enabled: bool) -> None:
    if sys.platform != "win32":
        return
    import winreg
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, app_command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass


def toggle_autostart(icon, item) -> None:
    set_autostart(not autostart_enabled())


def tray_image() -> Image.Image:
    image = Image.new("RGBA", (64, 64), (16, 20, 29, 255))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(57, 125, 224, 255))
    draw.ellipse((15, 15, 49, 49), outline="white", width=5)
    draw.rectangle((32, 13, 52, 32), fill=(57, 125, 224, 255))
    draw.line((34, 30, 47, 17), fill="white", width=5)
    return image


def connection_details() -> str:
    addresses = sorted({
        item[4][0]
        for item in socket.getaddrinfo(socket.gethostname(), None)
        if ":" not in item[4][0] and not item[4][0].startswith("127.")
    })
    lines = [
        "Control is running in the background.",
        "",
        f"Device name: {DEVICE_NAME}",
        f"Device ID: {DEVICE_ID}",
        "",
        f"This laptop: {LOCAL_URL}",
        "Phone on the same trusted Wi-Fi:",
    ]
    lines.extend(f"http://{address}:{PORT}" for address in addresses)
    lines.extend(["", "Access token:", TOKEN, "", "Keep this token private."])
    return "\n".join(lines)


def show_details(icon, item) -> None:
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(0, connection_details(), "Control — Connection details", 0x40)
    else:
        icon.notify(connection_details(), "Control")


def open_control(icon, item) -> None:
    webbrowser.open(LOCAL_URL)


def main() -> None:
    if not acquire_single_instance():
        return

    config = uvicorn.Config(
        app,
        host=HOST,
        port=PORT,
        log_level="warning",
        access_log=False,
        log_config=None,  # pythonw.exe has no stdout/stderr console to inspect
    )
    server = uvicorn.Server(config)
    server_thread = threading.Thread(target=server.run, name="Control-Web-Server", daemon=True)
    server_thread.start()

    menu = pystray.Menu(
        pystray.MenuItem("Open Control", open_control, default=True),
        pystray.MenuItem("Show connection details", show_details),
        pystray.MenuItem("Start with Windows", toggle_autostart, checked=lambda item: autostart_enabled()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Exit Control", lambda icon, item: (setattr(server, "should_exit", True), icon.stop())),
    )
    icon = pystray.Icon(APP_NAME, tray_image(), "Control — remote desktop agent", menu)
    icon.run()


if __name__ == "__main__":
    main()
