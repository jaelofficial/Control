# Control

Control is a personal remote-desktop application for controlling your own Windows laptop from your phone.

## Current capabilities

- Windows background agent with a system-tray icon
- Token-protected HTTP API and authenticated WebSocket session
- Screen streaming with multi-monitor support
- Choose one display or view both displays side by side
- Touch-based mouse control, keyboard input and shortcuts
- File manager starts at **This PC** and lists available Windows drives
- Upload, download, rename and move items to the Windows Recycle Bin
- Clipboard text sharing
- Open a file, folder or application by path
- Phone-friendly browser interface
- A persistent access credential and unique device ID generated automatically for each installation
- Installer configures Control to start automatically when the Windows user signs in

## Windows: single-file EXE

1. Download `Control.exe` from the latest successful GitHub Actions run's **Control-Windows-EXE** artifact.
2. Close any older Control instance, then double-click `Control.exe`.
3. On first launch, Control silently copies itself to `%LOCALAPPDATA%\Programs\Control\Control.exe`, starts from that location, and configures itself to start automatically when the current Windows user signs in. There is no setup wizard and no Python installation required.
4. Control runs in the background and appears in the Windows notification area/system tray. Use the tray menu to open Control, show connection details, change the startup setting, or exit.
5. The first launch creates a unique device ID and a strong access token in the current Windows user's application data folder:
   - `%APPDATA%\Control\device.id`
   - `%APPDATA%\Control\access.token`

The device ID and access token persist across restarts and app updates. Do not delete this data folder unless you intentionally want to reset the device identity and token. Keep the access token private. Use **Show connection details** in the Control system-tray menu to view the device name, device ID, local addresses and access token.

To update Control, exit the running app, then double-click the newly downloaded EXE. It replaces the per-user copy and starts the updated version. If Windows Smart App Control or Defender warns about an unsigned build, do not disable security protections; this experimental build is not yet code-signed.

## Connecting from a phone (current LAN version)

The current release requires the phone and Windows laptop to be connected to the same trusted local network (usually the same Wi-Fi network).

1. Start Control on the Windows laptop.
2. On the laptop, open the Windows notification area/system tray, right-click the **Control** icon and choose **Show connection details**.
3. Find one of the listed local addresses. It will look like:

   `http://192.168.1.25:8765`

   The IP address is specific to that laptop and network. The port number for this version is **8765**.
4. On the phone, open a web browser and enter the laptop's full address, including the port number. For example: `http://192.168.1.25:8765`.
5. Enter the access token shown in **Show connection details** and connect. The phone browser can remember access on a personal, locked phone; do not save the token on a shared device.

**Important:** Do not use `127.0.0.1` on the phone; that address points to the phone itself. Use the laptop's local IPv4 address displayed by Control. If multiple addresses are listed, choose the address belonging to the network both devices are using.

If the page does not load, confirm both devices are on the same trusted network, Control is running, and Windows Firewall permits Control on that network. Do not disable the firewall or expose port 8765 directly to the public internet.

## Development setup

For contributors running from source:

- Windows 10/11 laptop
- Python 3.10+

1. Clone the repository: `git clone https://github.com/jaelofficial/Control.git`
2. Enter the folder: `cd Control`
3. Create a virtual environment: `py -m venv .venv`
4. Activate it:
   - PowerShell: `.venv\Scripts\Activate.ps1`
   - Git Bash: `source .venv/Scripts/activate`
5. Install dependencies: `python -m pip install -r requirements.txt`
6. Start the desktop agent: `python -m agent.desktop`

The first start creates the persistent identity and access credential in the current Windows user's application data folder. Later starts reuse them.

## File access and Windows permissions

The file manager starts at **This PC** and lists mounted drive letters. It can navigate to locations that the Windows account running Control is allowed to access. Windows may deny access to protected system folders or files owned by another account; Control does not bypass Windows permissions or User Account Control.

Deleting an item moves it to the Windows Recycle Bin where supported. Some removable, network, or protected locations may not support Recycle Bin operations.

## Internet access status

The current release is for local-network access only. The phone and laptop must be on the same reachable local network. Internet connectivity between different networks using WebRTC, signaling and TURN relay is planned but is not enabled yet.

Do not expose the current development server directly to the public internet or configure router port forwarding for port 8765.

## Security

Control is intended for transparent, authorized access to the owner's own computer. It will not hide its process, disable security software, or bypass Microsoft Defender. The application runs in the signed-in Windows user's session because screen capture, keyboard and mouse control require an interactive desktop.

This is an experimental development build, not yet a hardened remote-access product. Screen performance depends on the laptop, display resolution, browser and network. The stream currently targets up to 15 FPS; actual performance may be lower.

## Building the standalone Windows EXE

Build Windows executables on Windows (for example, through the repository's Windows GitHub Actions runner). PyInstaller does not cross-compile: build a separate executable on each target operating system.

On Windows, from the project folder in Git Bash:

```bash
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name Control --add-data "web;web" run_control.py
```

This produces one self-contained file: `dist/Control.exe`. It includes the Python runtime, installed dependencies, and web interface assets. The first run silently copies the EXE into the current user's local Programs folder so Windows startup can launch it from a stable path.
