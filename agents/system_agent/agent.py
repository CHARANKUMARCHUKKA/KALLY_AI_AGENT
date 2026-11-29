"""
System Agent for Kally.
Monitors PC hardware telemetry, evaluates safety thresholds (CPU, RAM, GPU NVML, Drive C/D storage),
and fires alert events across the Kally event bus when anomalous conditions arise.
"""

from typing import Dict, Any, List
from kally.config import Config
from integrations.windows.system_controller import system_controller
from core.event_bus import bus


class SystemAgent:
    def __init__(self):
        self.name = "SystemAgent"
        # Safety thresholds
        self.thresholds = {
            "gpu_temp_c": 80.0,
            "cpu_percent": 90.0,
            "ram_percent": 90.0,
            "c_drive_min_gb": 15.0,
            "d_drive_min_gb": 10.0
        }

    def check_health(self) -> Dict[str, Any]:
        """Evaluates live system telemetry against safety thresholds."""
        telemetry = system_controller.get_system_telemetry()
        alerts: List[Dict[str, Any]] = []

        # 1. CPU check
        cpu = telemetry.get("cpu_percent", 0.0)
        if cpu >= self.thresholds["cpu_percent"]:
            alerts.append({
                "component": "CPU",
                "level": "warning",
                "message": f"High CPU utilization: {cpu}% exceeds safety threshold of {self.thresholds['cpu_percent']}%."
            })

        # 2. RAM check
        ram = telemetry.get("ram_percent", 0.0)
        if ram >= self.thresholds["ram_percent"]:
            alerts.append({
                "component": "RAM",
                "level": "warning",
                "message": f"High RAM usage: {ram}% ({telemetry.get('ram_used_gb')} GB used)."
            })

        # 3. GPU check (NVML)
        gpu = telemetry.get("gpu", {})
        if gpu:
            temp = gpu.get("temperature_c", 0.0)
            if temp >= self.thresholds["gpu_temp_c"]:
                alerts.append({
                    "component": "GPU",
                    "level": "critical",
                    "message": f"NVIDIA RTX 3050 temperature {temp}°C exceeds safety threshold of {self.thresholds['gpu_temp_c']}°C!"
                })

        # 4. Storage checks
        c_free = telemetry.get("system_disk_c_free_gb", 100.0)
        if c_free < self.thresholds["c_drive_min_gb"]:
            alerts.append({
                "component": "Disk_C",
                "level": "warning",
                "message": f"Drive C: is critically congested with only {c_free} GB free. Ensure models remain quarantined on D:."
            })

        d_free = telemetry.get("primary_disk_d_free_gb", 100.0)
        if d_free < self.thresholds["d_drive_min_gb"]:
            alerts.append({
                "component": "Disk_D",
                "level": "critical",
                "message": f"Drive D: storage is running low with {d_free} GB remaining."
            })

        # Determine overall status
        status = "healthy"
        if any(a["level"] == "critical" for a in alerts):
            status = "critical"
        elif alerts:
            status = "warning"

        # Publish alert event if any warnings exist
        if alerts:
            bus.publish("system_threshold_alert", {"status": status, "alerts": alerts})

        return {
            "status": status,
            "alerts": alerts,
            "telemetry": telemetry
        }

    def get_diagnostics(self) -> Dict[str, Any]:
        """Provides a comprehensive diagnostic breakdown."""
        health = self.check_health()
        t = health["telemetry"]
        gpu = t.get("gpu", {})
        gpu_summary = f"NVIDIA RTX 3050 ({gpu.get('temperature_c', 0)}°C, {gpu.get('vram_used_mb', 0)}/{gpu.get('vram_total_mb', 0)} MB VRAM)" if gpu else "Integrated Graphics / NVML offline"

        report = (
            f"=== KALLY SYSTEM DIAGNOSTIC REPORT ===\n"
            f"Health Status: {health['status'].upper()}\n"
            f"CPU Load:      {t.get('cpu_percent')}%\n"
            f"Memory (RAM):  {t.get('ram_used_gb')}/{t.get('ram_total_gb')} GB ({t.get('ram_percent')}%)\n"
            f"Dedicated GPU: {gpu_summary}\n"
            f"Primary (D:):  {t.get('primary_disk_d_free_gb')} GB free ({t.get('primary_disk_d_percent')}% used)\n"
            f"System (C:):   {t.get('system_disk_c_free_gb')} GB free ({t.get('system_disk_c_percent')}% used)\n"
        )
        if health["alerts"]:
            report += "\nActive Alerts:\n" + "\n".join(f"- [{a['level'].upper()}] {a['message']}" for a in health["alerts"])
        else:
            report += "\nAll components functioning within safe operational thresholds."

        return {
            "status": "success",
            "report": report,
            "health": health
        }

    def execute_directive(self, directive: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Standard Kally agent directive executor."""
        params = params or {}
        d = directive.upper()

        if d == "CHECK_HEALTH":
            return self.check_health()

        elif d == "GET_DIAGNOSTICS":
            return self.get_diagnostics()

        return {
            "status": "error",
            "message": f"Unknown directive '{directive}' for SystemAgent."
        }
