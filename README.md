# Control

Control is a personal remote-desktop project for controlling your own Windows laptop from your phone.

## Current MVP

- Python + FastAPI laptop agent
- Token-protected HTTP API and authenticated WebSocket session
- WebSocket screen streaming (target: up to 15 FPS; actual rate depends on capture and network speed)
- Multi-monitor support: select an individual display or view both side by side
- Touch control mapped to the selected display's actual Windows desktop coordinates
- Direct screen tapping and dragging mapped to laptop screen coordinates
- Screen zoom controls
- Keyboard input and shortcuts
- Authenticated file manager for browsing the current Windows user's home folder, uploading, downloading, renaming, and deleting files (100 MB upload limit)\n- Clipboard text sharing between phone and laptop\n- Open a file or folder by path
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
   - PowerShell: `.\.venv\Scripts\Activate.ps1`
   - Git Bash: `source .venv/Scripts/activate`
5. Install dependencies:
   `pip install -r requirements.txt`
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

Tailscale creates an encrypted private network between your devices, so they do not need to be on the same Wi-Fi. It can establish a direct connection or relay encrypted traffic when a direct path is unavailable. Keep Tailscale connected and keep the laptop awake and the Control agent running. Press Disconnect in Control when finished.

Bluetooth pairing by itself is not a suitable transport for this screen-streaming application: it does not automatically provide a browser-accessible network path, and its bandwidth is a poor fit for continuous desktop video. Tailscale is the recommended route for the always-online, cross-network use case. Bluetooth is not required.

To update an existing clone, stop the running server with Ctrl+C, then run `git pull origin main` from the project folder before starting it again.

You can set a stable token before starting the server with the `CONTROL_TOKEN` environment variable. Keep it private.

## Safety

This software can control your computer. Use it only on devices you own or are authorized to administer. Start with a trusted private Wi-Fi network. The local Wi-Fi connection uses HTTP and should only be used on a trusted private network. For remote access, use the private Tailscale network so traffic is encrypted between devices. Do not port-forward port 8765 or expose this development server directly to the public internet.

The project intentionally does not provide arbitrary shell execution. File/folder opening uses the operating system's normal file-opening mechanism. The file manager restricts operations to the Windows account's home folder and requires the access token for every request. Deletion is permanent, so confirm the selected item before proceeding. Clipboard access is limited to text.

## Development status

This is an experimental MVP, not a hardened remote-access product. Streaming performance depends on the laptop, screen resolution, browser, and Wi-Fi connection. The stream targets up to 15 FPS and is not full-motion 30/60 FPS video. Capturing multiple high-resolution displays can reduce the actual frame rate.
