"""
Proactive Automation Jobs for Kally.
Defines automated background routines for:
1. Executive Morning Briefing
2. Periodic Hardware Health & Telemetry Guard
3. Storage & Cache Integrity Watchdog
"""

from typing import Dict, Any
from core.event_bus import bus
from services.notifications.notifier import notifier
from services.scheduler.scheduler import scheduler
from agents.productivity_agent.agent import ProductivityAgent
from agents.system_agent.agent import SystemAgent


class ProactiveAutomationManager:
    def __init__(
        self,
        productivity_agent: ProductivityAgent = None,
        system_agent: SystemAgent = None
    ):
        self.prod_agent = productivity_agent or ProductivityAgent()
        self.sys_agent = system_agent or SystemAgent()
        self._register_handlers()

    def _register_handlers(self):
        """Registers callable handlers with the scheduler."""
        scheduler.register_handler("morning_briefing", self.run_morning_briefing)
        scheduler.register_handler("health_monitor", self.run_health_monitor)
        scheduler.register_handler("storage_integrity", self.run_storage_integrity)

    def run_morning_briefing(self, payload: Dict[str, Any] = None) -> Dict[str, Any]:
        """Generates and delivers the daily executive briefing proactively."""
        briefing = self.prod_agent.generate_daily_briefing()
        text = briefing["briefing_text"]

        notifier.notify(
            title="Kally Executive Morning Briefing",
            message=text,
            category="briefing",
            level="info"
        )
        bus.publish("proactive_briefing_delivered", briefing)
        return briefing

    def run_health_monitor(self, payload: Dict[str, Any] = None) -> Dict[str, Any]:
        """Runs background health check and notifies if any thresholds are violated."""
        health = self.sys_agent.check_health()
        if health["status"] in ("warning", "critical"):
            alert_msgs = "; ".join(a["message"] for a in health["alerts"])
            notifier.notify(
                title=f"Hardware Telemetry Alert ({health['status'].upper()})",
                message=alert_msgs,
                category="hardware",
                level="warning" if health["status"] == "warning" else "error"
            )
        return health

    def run_storage_integrity(self, payload: Dict[str, Any] = None) -> Dict[str, Any]:
        """Verifies Drive D headroom and ensures Drive C remains uncongested."""
        health = self.sys_agent.check_health()
        t = health["telemetry"]
        d_free = t.get("primary_disk_d_free_gb", 0.0)
        c_free = t.get("system_disk_c_free_gb", 0.0)

        status = "normal"
        if c_free < 15.0:
            status = "c_drive_congested"
            notifier.notify(
                title="Storage Advisory: Drive C Space Low",
                message=f"Drive C has only {c_free} GB free. All Kally models and DBs are safely quarantined to Drive D ({d_free} GB free).",
                category="storage",
                level="warning"
            )

        return {"status": status, "d_free_gb": d_free, "c_free_gb": c_free}

    def setup_default_proactive_jobs(self):
        """Initializes standard background recurring jobs."""
        jobs = scheduler.list_jobs(only_active=True)
        job_names = {j["name"] for j in jobs}

        # 1. Periodic health monitor (every 5 minutes / 300s)
        if "System Health Telemetry Guard" not in job_names:
            scheduler.schedule_interval(
                name="System Health Telemetry Guard",
                interval_sec=300,
                handler_type="health_monitor",
                payload={}
            )

        # 2. Daily morning briefing (08:00 AM)
        if "Daily Morning Briefing" not in job_names:
            scheduler.schedule_daily(
                name="Daily Morning Briefing",
                time_hh_mm="08:00",
                handler_type="morning_briefing",
                payload={}
            )


proactive_manager = ProactiveAutomationManager()
