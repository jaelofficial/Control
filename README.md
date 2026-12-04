# Control

Control is a personal remote-desktop project for controlling your own Windows laptop from your phone.

## Current MVP

- Python + FastAPI laptop agent
- Password/token-protected API
- Live screen snapshots
- Mouse movement, clicks and scrolling
- Keyboard input and shortcuts
- Open a file, folder, or application by path
- Phone-friendly browser interface

## Requirements

- Windows 10/11 laptop (initial target)
- Python 3.10+
- Phone and laptop on the same trusted Wi-Fi network for the first version

## Setup

1. Clone this repository:
   `git clone https://github.com/jaelofficial/Control.git`
2. Enter the folder:
   `cd Control`
3. Create and activate a virtual environment:
   `py -m venv .venv`
   `.venv\\Scripts\\activate`
4. Install dependencies:
   `pip install -r requirements.txt`
5. Start the agent:
   `python -m uvicorn agent.main:app --host 0.0.0.0 --port 8765`

On startup, the terminal prints a randomly generated access token and the laptop's LAN address. Open that address from your phone, enter the token, and connect.

You can set a stable token before starting the server with the `CONTROL_TOKEN` environment variable. Keep it private.

## Safety

This software can control your computer. Use it only on devices you own or are authorized to administer. Start with a trusted private Wi-Fi network. Do not port-forward port 8765 or expose this development server directly to the public internet. Remote internet access will be added only with a secure transport and stronger pairing/session controls.

The current MVP intentionally does not provide arbitrary shell execution. File/application opening uses the operating system's normal file-opening mechanism.

## Development status

Early MVP. Screen refresh and input control are experimental; this is not yet a hardened remote-access product.
