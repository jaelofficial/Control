# Control

Control is a personal remote-desktop project for controlling your own Windows laptop from your phone.

## Current MVP

- Python + FastAPI laptop agent
- Token-protected HTTP API and authenticated WebSocket session
- WebSocket screen streaming (target: approximately 10 FPS)
- Direct screen tapping and dragging mapped to laptop screen coordinates
- Screen zoom controls
- Keyboard input and shortcuts
- Open a file or folder by path
- Phone-friendly browser interface

## Requirements

- Windows 10/11 laptop (initial target)
- Python 3.10+
- Phone and laptop on the same trusted Wi-Fi network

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

On startup, the terminal prints a randomly generated access token and the laptop's LAN address. Open that address from your phone, enter the token, and connect.

To update an existing clone, stop the running server with Ctrl+C, then run `git pull origin main` from the project folder before starting it again.

You can set a stable token before starting the server with the `CONTROL_TOKEN` environment variable. Keep it private.

## Safety

This software can control your computer. Use it only on devices you own or are authorized to administer. Start with a trusted private Wi-Fi network. The current local-network connection uses HTTP, so do not use it on untrusted Wi-Fi, port-forward port 8765, or expose this development server directly to the public internet. Remote internet access will require a secure transport and stronger pairing/session controls.

The project intentionally does not provide arbitrary shell execution. File/folder opening uses the operating system's normal file-opening mechanism.

## Development status

This is an experimental MVP, not a hardened remote-access product. Streaming performance depends on the laptop, screen resolution, browser, and Wi-Fi connection. The stream currently targets approximately 10 FPS; it is not full-motion 30/60 FPS video.
