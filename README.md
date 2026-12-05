# Control

Control is a personal remote-desktop project for controlling your own Windows laptop from your phone.

## Current MVP

- Python + FastAPI laptop agent
- Token-protected HTTP API and authenticated WebSocket session
- WebSocket screen streaming (target: up to 15 FPS; actual rate depends on capture and network speed)
- Multi-monitor support: select an individual display or view both side by side
- Touch control mapped to the selected display's actual Windows desktop coordinates
- Keyboard input and shortcuts
- File manager with a **This PC** view, mounted drive navigation, upload, download, and rename
- File deletion moves items to the Windows Recycle Bin where supported
- Clipboard text sharing between phone and laptop
- Open a file or folder by path
- Phone-friendly browser interface

## Requirements

- Windows 10/11 laptop (initial target)
- Python 3.10+
- Phone and laptop on the same trusted Wi-Fi network, or connected to the same private Tailscale network for remote access

## Setup

1. Clone this repository:
   `git clone https://github.com/jaelofficial/Control.git`
2. Enter the folder:
   `cd Control`
3. Create a virtual environment:
   `py -m venv .venv`
4. Activate it:
   - PowerShell: `..venv\Scripts\Activate.ps1`
   - Git Bash: `source .venv/Scripts/activate`
5. Install dependencies:
   `python -m pip install -r requirements.txt`
6. Start the agent:
   `python -m uvicorn agent.main:app --host 0.0.0.0 --port 8765`

On startup, the terminal prints a randomly generated access token and available network addresses. Open the laptop address from your phone, enter the token, and connect.

## Remote access from different networks

For secure access when the phone and laptop are on different internet connections, use **Tailscale** on both devices:

1. Install Tailscale on the Windows laptop from https://tailscale.com/download.
2. Install the Tailscale app on the phone.
3. Sign in to the same personal Tailscale account on both devices and connect both to the tailnet.
4. On the laptop, open Tailscale and copy its Tailscale IPv4 address (usually starts with `100.`).
5. Keep the Control agent running. On the phone, open `http://TAILSCALE-IP:8765`, replace the example with the laptop's Tailscale IP, enter the Control access token, and connect.

Tailscale creates an encrypted private network between your devices, so they do not need to be on the same Wi-Fi. Keep Tailscale connected and keep the laptop awake and signed in. Do not port-forward port 8765 or expose this development server directly to the public internet.

## File access and Windows permissions

The file manager starts at **This PC** and lists mounted drive letters. It can navigate to any path that the Windows account running Control is allowed to access. Windows may deny access to protected system folders or files owned by another account; Control does not bypass Windows permissions or UAC. To perform an administrator-only operation, use Windows' normal elevation process locally.

Deleting a file or folder sends it to the Recycle Bin where supported, rather than intentionally deleting it permanently. Some removable, network, or protected locations may not support Recycle Bin operations.

## Authentication and background operation

The development version generates a random token at startup unless `CONTROL_TOKEN` is set. Keep it private. The planned Windows installer will generate and securely persist a device credential, register Control to start when you sign in, and provide a visible system-tray control. It will run in your interactive desktop session because screen capture, mouse/keyboard input, and clipboard access require that session.

For remote access, the recommended design is a private Tailscale connection plus Control authentication. You should not expose an unauthenticated remote desktop endpoint to the public internet.

## Security software

Control is a legitimate remote-control application and should remain visible to Windows and the user. The project will not hide its process or bypass Microsoft Defender. To reduce false positives, distribute a transparent installer, avoid obfuscation, sign release binaries where practical, and submit any confirmed false positive to Microsoft for review.

## Development status

This is an experimental MVP, not a hardened remote-access product. Streaming performance depends on the laptop, screen resolution, browser, and network. The stream targets up to 15 FPS and is not full-motion 30/60 FPS video.
