from __future__ import annotations

import ctypes
import os
import socket
import subprocess
import sys
import threading
import webbrowser
import shutil
from pathlib import Path

import pystray
import pyperclip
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


def installed_executable() -> Path:
    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    return local_app_data / "Programs" / "Control" / "Control.exe"


def ensure_portable_install() -> bool:
    """Silently copy the one-file app to a stable per-user location on first run."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return True

    source = Path(sys.executable).resolve()
    destination = installed_executable().resolve()
    if os.path.normcase(str(source)) == os.path.normcase(str(destination)):
        return True

    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        import winreg
        run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{destination}" --background')
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen(
            [str(destination), "--background"],
            cwd=str(destination.parent),
            close_fds=True,
            creationflags=flags,
        )
        return False
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(
            None,
            f"Control could not set itself up.\n\n{exc}",
            "Control",
            0x10,
        )
        return False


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
        # A native, selectable token field with a dedicated Copy button is
        # easier to use than a MessageBox, whose text cannot be selected.
        import tkinter as tk
        from tkinter import ttk

        details = connection_details()
        root = tk.Tk()
        root.title("Control — Connection details")
        root.resizable(False, False)

        def close_details() -> None:
            root.quit()
            root.destroy()

        container = ttk.Frame(root, padding=16)
        container.grid(row=0, column=0, sticky="nsew")
        ttk.Label(container, text="Control is running in the background.").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10)
        )
        ttk.Label(container, text=f"Device name: {DEVICE_NAME}").grid(
            row=1, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(container, text=f"Device ID: {DEVICE_ID}").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(0, 10)
        )
        ttk.Label(container, text=f"This laptop: {LOCAL_URL}").grid(
            row=3, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(container, text="Phone on the same trusted Wi-Fi:").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(0, 4)
        )
        row = 5
        for address in sorted({
            item[4][0]
            for item in socket.getaddrinfo(socket.gethostname(), None)
            if ":" not in item[4][0] and not item[4][0].startswith("127.")
        }):
            ttk.Label(container, text=f"http://{address}:{PORT}").grid(
                row=row, column=0, columnspan=2, sticky="w"
            )
            row += 1

        ttk.Label(container, text="Access token:").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(12, 4)
        )
        token_entry = ttk.Entry(container, width=58)
        token_entry.insert(0, TOKEN)
        token_entry.configure(state="readonly")
        token_entry.grid(row=row + 1, column=0, sticky="ew", padx=(0, 8))

        status = tk.StringVar(value="Keep this token private.")
        def copy_token() -> None:
            try:
                # pyperclip uses the native Windows clipboard API and works
                # reliably from the tray callback thread as well as Tk's UI.
                pyperclip.copy(TOKEN)
                if pyperclip.paste() != TOKEN:
                    raise RuntimeError("Windows did not confirm the copied token.")
                status.set("Access token copied. Paste it into your phone.")
            except Exception as exc:
                status.set(f"Could not copy token: {exc}")

        ttk.Button(container, text="Copy token", command=copy_token).grid(
            row=row + 1, column=1, sticky="ew"
        )
        ttk.Label(container, textvariable=status).grid(
            row=row + 2, column=0, columnspan=2, sticky="w", pady=(8, 10)
        )
        ttk.Button(container, text="Close", command=close_details).grid(
            row=row + 3, column=0, columnspan=2, sticky="e"
        )
        token_entry.bind("<Control-a>", lambda event: (token_entry.selection_range(0, "end"), "break"))
        root.bind("<Escape>", lambda event: close_details())
        root.protocol("WM_DELETE_WINDOW", close_details)
        root.update_idletasks()
        width, height = root.winfo_width(), root.winfo_height()
        x = max(0, (root.winfo_screenwidth() - width) // 2)
        y = max(0, (root.winfo_screenheight() - height) // 2)
        root.geometry(f"+{x}+{y}")
        root.mainloop()
    else:
        icon.notify(connection_details(), "Control")


def open_control(icon, item) -> None:
    webbrowser.open(LOCAL_URL)


def main() -> None:
    if not ensure_portable_install():
        return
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
