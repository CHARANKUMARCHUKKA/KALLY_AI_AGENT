"""
Launches Kally Desktop HUD in native application window mode.
Uses Edge/Chrome kiosk/app mode for a frameless, standalone desktop experience.
"""

import os
import subprocess
import webbrowser
from pathlib import Path
from ..config import Config


def get_browser_executable() -> str | None:
    """Finds available Edge or Chrome binary path on Windows."""
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]

    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def launch_hud_window(port: int = None):
    """Opens HUD in dedicated app-mode window or standard browser."""
    target_port = port or Config.HUD_PORT
    url = f"http://{Config.HUD_HOST}:{target_port}"

    browser_exe = get_browser_executable()
    if browser_exe:
        try:
            cmd = [browser_exe, f"--app={url}", "--window-size=1200,800"]
            subprocess.Popen(cmd)
            return
        except Exception as e:
            print(f"[HUD Window] Falling back to default browser: {e}")

    # Fallback to default browser
    webbrowser.open(url)
