# Control

Control is a personal remote-desktop project for controlling your own Windows laptop from your phone.

## Current development build

- Python + FastAPI laptop agent
- Token-protected HTTP API and authenticated WebSocket session
- Screen streaming with multi-monitor support
- Choose one display or view both displays side by side
- The agent keeps all detected displays updated so switching between screens is immediate
- Touch-based mouse control, keyboard input and shortcuts
- File manager starts at **This PC** and lists available Windows drives
- Upload, download, rename and move items to the Windows Recycle Bin
- Clipboard text sharing
- Open a file, folder or application by path
- Phone-friendly browser interface
- Local access credential persists across agent restarts

## Requirements

- Windows 10/11 laptop
- Python 3.10+
- For the current development build, phone and laptop must be on the same trusted Wi-Fi network

## Setup

1. Clone the repository:
   `git clone https://github.com/jaelofficial/Control.git`
2. Enter the folder:
   `cd Control`
3. Create a virtual environment:
   `py -m venv .venv`
4. Activate it:
   - PowerShell: `.venv\\Scripts\\Activate.ps1`
   - Git Bash: `source .venv/Scripts/activate`
5. Install dependencies:
   `python -m pip install -r requirements.txt`
6. Start the agent:
   `python -m uvicorn agent.main:app --host 0.0.0.0 --port 8765`

The first start creates a persistent access credential in the current Windows user's application data folder and prints it in the terminal. Later starts reuse the same credential. Keep it private.

Open the laptop's local network address from your phone, enter the credential, and connect. You can select **Remember this phone** to keep the credential in that browser's local storage, so you do not have to type it on every visit. Only enable this on your own locked phone; use **Forget saved access** to remove it. This is a convenience feature, not the final one-time pairing and revocation system.

## File access and Windows permissions

The file manager starts at **This PC** and lists mounted drive letters. It can navigate to locations that the Windows account running Control is allowed to access. Windows may deny access to protected system folders or files owned by another account; Control does not bypass Windows permissions or User Account Control.

Deleting an item moves it to the Windows Recycle Bin where supported. Some removable, network, or protected locations may not support Recycle Bin operations.

## Remote access and installer status

Remote access across different networks, one-time phone pairing, the Windows installer, automatic startup, and system-tray controls are still being developed. Do not expose the current development server directly to the public internet or configure router port forwarding for port 8765.

The intended remote design is a secure peer connection with a small managed signaling service, so the screen stream does not need to pass through a general-purpose cloud relay. The final app will keep authentication enabled and provide a way to revoke a paired phone.

## Security

Control is intended for transparent, authorized access to the owner's own computer. It will not hide its process, disable security software, or bypass Microsoft Defender. The eventual installer should be transparent, signed where practical, and easy to uninstall.

This is an experimental development build, not yet a hardened remote-access product. Screen performance depends on the laptop, display resolution, browser and network. The stream currently targets up to 15 FPS; actual performance may be lower.

## Windows background application (first packaged build)

Control now includes a Windows system-tray launcher. It runs the local web agent in the background, provides **Open Control** and **Show connection details** from its tray menu, and lets you enable or disable **Start with Windows**. It remains a normal user-session app because screen capture, keyboard and mouse control need the signed-in desktop; it is not installed as a Windows service.

### Build the Windows app

On Windows, from the project folder in Git Bash:

```bash
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --windowed --name Control --add-data "web;web" run_control.py
```

This creates `dist/Control/Control.exe` and its supporting files. Install Inno Setup, open `installer/Control.iss`, and compile it to create the Windows setup installer. The installer creates a Start Menu shortcut; the app's tray menu controls automatic startup.

The first packaged build still serves the phone interface over the local network only. Internet access between different networks, secure pairing and a managed signaling service are separate features and are not enabled by this installer. Keep the app updated and do not expose port 8765 directly to the public internet.
