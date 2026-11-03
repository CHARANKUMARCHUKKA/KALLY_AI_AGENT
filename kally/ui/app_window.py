"""
Launches Kally Desktop HUD in native application window mode.
Uses Edge/Chrome kiosk/app mode for a frameless, standalone desktop experience.
"""

import subprocess
import webbrowser
import time
from ..config import Config


def launch_hud_window():
    """Opens HUD in dedicated app-mode window or standard browser."""
    url = f"http://{Config.HUD_HOST}:{Config.HUD_PORT}"
    
    # Try Edge in App mode (available by default on Windows 10/11)
    edge_commands = [
        ["msedge", f"--app={url}", "--window-size=1200,800"],
        ["chrome", f"--app={url}", "--window-size=1200,800"],
    ]

    for cmd in edge_commands:
        try:
            subprocess.Popen(cmd, shell=True)
            return
        except Exception:
            continue

    # Fallback to default browser
    webbrowser.open(url)
