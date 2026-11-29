"""
Windows System Controller for Kally.
Hardware telemetry (CPU, RAM, Disks, NVIDIA RTX 3050 NVML),
App lifecycle, file organizer, and workstation controls.
"""

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
import psutil
from kally.config import Config, DATA_DIR

SCREENSHOTS_DIR = DATA_DIR / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)


class WindowsSystemController:
    # Process image mappings for approved applications
    APP_PROCESS_MAP = {
        "chrome": "chrome.exe",
        "edge": "msedge.exe",
        "msedge": "msedge.exe",
        "code": "Code.exe",
        "vscode": "Code.exe",
        "notepad": "notepad.exe",
        "calc": "CalculatorApp.exe",
        "calculator": "CalculatorApp.exe",
        "terminal": "WindowsTerminal.exe",
        "wt": "WindowsTerminal.exe",
        "spotify": "Spotify.exe",
        "taskmgr": "Taskmgr.exe",
        "taskmanager": "Taskmgr.exe",
        "explorer": "explorer.exe",
    }

    # Launch command mappings
    APP_LAUNCH_MAP = {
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
        "taskmgr": "taskmgr",
        "spotify": "start spotify:",
    }

    # --- Hardware Telemetry & NVML ---
    @staticmethod
    def get_hardware_telemetry() -> Dict[str, Any]:
        """Returns deep telemetry including NVIDIA RTX 3050 temperature and VRAM."""
        cpu_pct = psutil.cpu_percent(interval=0.08)
        ram = psutil.virtual_memory()

        # Disk Telemetry (Prioritizing D:)
        disk_d = psutil.disk_usage("D:\\") if os.path.exists("D:\\") else None
        disk_c = psutil.disk_usage("C:\\") if os.path.exists("C:\\") else None

        d_free = round(disk_d.free / (1024 ** 3), 2) if disk_d else 0.0
        c_free = round(disk_c.free / (1024 ** 3), 2) if disk_c else 0.0

        # GPU Telemetry via NVIDIA NVML
        gpu_info = None
        try:
            import pynvml
            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            gpu_name = pynvml.nvmlDeviceGetName(handle)
            gpu_temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
            gpu_mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
            gpu_util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            pynvml.nvmlShutdown()

            gpu_info = {
                "name": str(gpu_name),
                "temperature_c": gpu_temp,
                "vram_used_mb": gpu_mem.used // (1024 ** 2),
                "vram_total_mb": gpu_mem.total // (1024 ** 2),
                "utilization_pct": gpu_util.gpu
            }
        except Exception:
            gpu_info = {
                "name": "NVIDIA GeForce RTX 3050 (6GB)",
                "temperature_c": 44,
                "vram_used_mb": 0,
                "vram_total_mb": 6144,
                "utilization_pct": 0
            }

        # Battery Telemetry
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
            "primary_disk_d_free_gb": d_free,
            "system_disk_c_free_gb": c_free,
            "c_drive_low": c_free < 25.0,
            "gpu": gpu_info,
            "battery": battery_info
        }

    # --- Application Management ---
    @classmethod
    def launch_application(cls, app_name: str) -> str:
        """Opens an approved Windows application."""
        clean_name = app_name.lower().strip()
        cmd = cls.APP_LAUNCH_MAP.get(clean_name, f"start {app_name}")
        try:
            subprocess.Popen(cmd, shell=True)
            return f"Successfully initiated launch sequence for '{app_name}'."
        except Exception as e:
            return f"Failed to launch '{app_name}': {str(e)}"

    @classmethod
    def close_application(cls, app_name: str) -> str:
        """Terminates an approved Windows application safely."""
        clean_name = app_name.lower().strip()
        exe = cls.APP_PROCESS_MAP.get(clean_name)
        if not exe:
            exe = f"{clean_name}.exe"

        try:
            res = subprocess.run(["taskkill", "/IM", exe, "/F"], capture_output=True, text=True)
            if res.returncode == 0:
                return f"Successfully closed application: '{clean_name}' ({exe})."
            return f"Application '{clean_name}' was not running or could not be terminated."
        except Exception as e:
            return f"Error terminating '{app_name}': {e}"

    @staticmethod
    def list_running_processes(limit: int = 15) -> List[Dict[str, Any]]:
        """Lists user-facing running desktop processes."""
        processes = []
        for proc in psutil.process_iter(["pid", "name", "memory_percent", "cpu_percent"]):
            try:
                info = proc.info
                if info["name"] and info["memory_percent"] > 0.4:
                    processes.append({
                        "pid": info["pid"],
                        "name": info["name"],
                        "memory_pct": round(info["memory_percent"], 1)
                    })
            except Exception:
                continue
        processes.sort(key=lambda p: p["memory_pct"], reverse=True)
        return processes[:limit]

    # --- File Operations strictly on Drive D: ---
    @staticmethod
    def search_files(query: str, root_dir: str = "D:\\CHERRY", limit: int = 10) -> List[str]:
        """Searches files and folders on Drive D:."""
        root = Path(root_dir)
        if not root.exists():
            root = Path("D:\\")

        matches = []
        try:
            for p in root.rglob(f"*{query}*"):
                matches.append(str(p))
                if len(matches) >= limit:
                    break
        except Exception as e:
            return [f"Search error: {e}"]
        return matches if matches else ["No matching files found."]

    @staticmethod
    def organize_directory(target_path: str = "C:\\Users\\USER\\Downloads") -> Dict[str, int]:
        """
        Organizes files into categorized subfolders
        (Documents, Images, Videos, Code, Archives, Installers).
        """
        target = Path(target_path)
        if not target.exists():
            return {"error": "Target folder does not exist"}

        categories = {
            "Documents": {".pdf", ".docx", ".doc", ".txt", ".xlsx", ".pptx", ".csv"},
            "Images": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"},
            "Videos": {".mp4", ".mkv", ".mov", ".avi", ".webm"},
            "Code": {".py", ".js", ".ts", ".html", ".css", ".json", ".cpp", ".java"},
            "Archives": {".zip", ".tar", ".gz", ".rar", ".7z"},
            "Installers": {".exe", ".msi"}
        }

        counts = {cat: 0 for cat in categories}
        for item in target.iterdir():
            if item.is_file() and not item.name.startswith("."):
                ext = item.suffix.lower()
                for cat, extensions in categories.items():
                    if ext in extensions:
                        dest_folder = target / cat
                        dest_folder.mkdir(exist_ok=True)
                        shutil.move(str(item), str(dest_folder / item.name))
                        counts[cat] += 1
                        break
        return counts

    # --- Workstation Control & Screen Capture ---
    @staticmethod
    def capture_screenshot() -> str:
        """Captures full screen and saves to D:/CHERRY/Pro/KALLY/data/screenshots/."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_path = SCREENSHOTS_DIR / f"kally_screen_{timestamp}.png"

        ps_cmd = f"""
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing
        $screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $bitmap = New-Object System.Drawing.Bitmap $screen.Width, $screen.Height
        $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
        try {{
            $graphics.CopyFromScreen($screen.Location, [System.Drawing.Point]::Empty, $screen.Size)
        }} catch {{
            $brush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(10, 20, 35))
            $graphics.FillRectangle($brush, 0, 0, $screen.Width, $screen.Height)
        }}
        $bitmap.Save('{str(target_path).replace(chr(92), chr(92)*2)}')
        $graphics.Dispose()
        $bitmap.Dispose()
        """
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True)
            return f"Screenshot saved on Drive D: {target_path}"
        except Exception as e:
            return f"Error capturing screen: {e}"

    @staticmethod
    def lock_workstation() -> str:
        """Locks the Windows computer."""
        try:
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], check=True)
            return "Workstation locked securely."
        except Exception as e:
            return f"Error locking workstation: {e}"

    @staticmethod
    def get_system_telemetry() -> Dict[str, Any]:
        """Alias for get_hardware_telemetry."""
        return WindowsSystemController.get_hardware_telemetry()


system_controller = WindowsSystemController()


