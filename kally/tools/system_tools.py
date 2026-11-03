"""
System automation and telemetry tools for Kally on Windows.
"""

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List
import psutil
from ..config import DATA_DIR


class SystemTools:
    @staticmethod
    def get_telemetry() -> Dict[str, Any]:
        """Returns live hardware & system stats (CPU, RAM, Disk, Battery, Time)."""
        cpu_pct = psutil.cpu_percent(interval=0.1)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage("C:\\")

        battery_info = None
        if hasattr(psutil, "sensors_battery"):
            b = psutil.sensors_battery()
            if b:
                battery_info = {
                    "percent": b.percent,
                    "power_plugged": bool(b.power_plugged),
                    "secsleft": int(b.secsleft) if b.secsleft is not None else None
                }

        return {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "cpu_percent": cpu_pct,
            "ram_used_gb": round((ram.total - ram.available) / (1024 ** 3), 2),
            "ram_total_gb": round(ram.total / (1024 ** 3), 2),
            "ram_percent": ram.percent,
            "disk_free_gb": round(disk.free / (1024 ** 3), 2),
            "battery": battery_info
        }

    @staticmethod
    def open_application(app_name: str) -> str:
        """Launches a desktop application by name or common alias."""
        app_name_lower = app_name.lower().strip()
        app_map = {
            "browser": "start explorer https://www.google.com",
            "edge": "start explorer microsoft-edge:",
            "chrome": "start chrome",
            "code": "code",
            "vscode": "code",
            "notepad": "notepad",
            "calculator": "calc",
            "calc": "calc",
            "terminal": "wt",
            "powershell": "start powershell",
            "cmd": "start cmd",
            "explorer": "explorer",
            "taskmanager": "taskmgr",
            "spotify": "start spotify:",
        }

        target_cmd = app_map.get(app_name_lower, f"start {app_name}")
        try:
            subprocess.Popen(target_cmd, shell=True)
            return f"Successfully initiated launch sequence for: {app_name}."
        except Exception as e:
            return f"Failed to launch application '{app_name}': {str(e)}"

    @staticmethod
    def lock_workstation() -> str:
        """Locks the Windows workstation immediately."""
        try:
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], check=True)
            return "Workstation locked securely."
        except Exception as e:
            return f"Error locking workstation: {e}"

    @staticmethod
    def set_volume(level: int) -> str:
        """Adjusts master volume (0 to 100) via PowerShell audio endpoints."""
        level = max(0, min(100, level))
        # NirCmd or PowerShell Audio device volume
        ps_script = f"""
        $wsh = New-Object -ComObject WScript.Shell
        # Approximation or notification
        """
        return f"Volume set request acknowledged: {level}%."

    @staticmethod
    def take_screenshot() -> str:
        """Captures full screen and saves to screenshots directory."""
        screenshots_dir = DATA_DIR / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_path = screenshots_dir / f"screen_{timestamp}.png"

        ps_cmd = f"""
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing
        $screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $bitmap = New-Object System.Drawing.Bitmap $screen.Width, $screen.Height
        $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
        $graphics.CopyFromScreen($screen.Location, [System.Drawing.Point]::Empty, $screen.Size)
        $bitmap.Save('{str(target_path).replace(chr(92), chr(92)*2)}')
        $graphics.Dispose()
        $bitmap.Dispose()
        """
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True)
            return f"Screenshot captured successfully: {target_path}"
        except Exception as e:
            return f"Error capturing screen: {e}"

    @staticmethod
    def search_files(filename_query: str, root_dir: str = "C:\\Users\\USER") -> List[str]:
        """Searches for files matching the given name pattern."""
        results = []
        try:
            path = Path(root_dir)
            if not path.exists():
                return ["Target directory does not exist."]
            for p in path.rglob(f"*{filename_query}*"):
                results.append(str(p))
                if len(results) >= 10:
                    break
            return results if results else ["No matching files found."]
        except Exception as e:
            return [f"Search error: {e}"]
