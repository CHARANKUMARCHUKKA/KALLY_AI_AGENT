"""
Test suite for Milestone 6: Proactive Automation, Background Scheduler & Notification Engine.
Verifies persistent job scheduling on Drive D, interval/daily/once triggers,
proactive health monitoring, morning briefings, and orchestrator schedule directives.
"""

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# Force UTF-8 encoding
sys.stdout.reconfigure(encoding="utf-8")

# Setup project root
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from kally.config import Config
from core.event_bus import bus
from services.notifications.notifier import Notifier
from services.scheduler.scheduler import BackgroundScheduler
from services.scheduler.proactive_jobs import ProactiveAutomationManager
from core.orchestrator import KallyOrchestrator


def test_notifier():
    print("[*] Testing Persistent Notifier Engine on Drive D...")
    test_db = Config.DATA_DIR / "test_schedules.db"
    notifier = Notifier(db_path=test_db)
    assert str(test_db).startswith("D:"), f"Not on Drive D: {test_db}"

    # Listen on event bus
    delivered_events = []
    bus.subscribe("notification_delivered", lambda e: delivered_events.append(e))

    # 1. Send notification
    res = notifier.notify(
        title="Security Alert",
        message="Quarantined script completed successfully in sandbox.",
        category="security",
        level="info"
    )
    assert res["status"] == "success"
    assert len(delivered_events) > 0
    print(f"  [+] Notification sent and event bus triggered: {res['notification']['title']}")

    # 2. Check unread notifications
    unreads = notifier.get_unread()
    assert len(unreads) > 0
    assert unreads[0]["category"] == "security"

    # 3. Mark read
    cnt = notifier.mark_all_read()
    assert cnt > 0
    assert len(notifier.get_unread()) == 0
    print(f"  [+] Marked {cnt} notifications as read.")
    print("  [✓] Notifier tests PASSED.\n")


def test_background_scheduler():
    print("[*] Testing BackgroundScheduler & Persistent Job Execution...")
    test_db = Config.DATA_DIR / "test_schedules.db"
    sched = BackgroundScheduler(db_path=test_db)

    handled_events = []
    sched.register_handler("test_action", lambda payload: handled_events.append(payload))

    # 1. Schedule a job due 1 second in the past (immediately due)
    past_time = datetime.now() - timedelta(seconds=2)
    job_id = sched.schedule_once(
        name="Immediate Test Job",
        run_at=past_time,
        handler_type="test_action",
        payload={"msg": "Execution Verified"}
    )
    assert job_id > 0
    print(f"  [+] Scheduled one-off test job #{job_id}")

    # 2. Run tick to process due jobs
    executed = sched.tick()
    assert executed >= 1
    assert len(handled_events) == 1
    assert handled_events[0]["msg"] == "Execution Verified"
    print("  [+] Job ticked and handler executed successfully.")

    # 3. Schedule interval and daily jobs
    int_id = sched.schedule_interval(
        name="Telemetry Watchdog",
        interval_sec=120,
        handler_type="test_action",
        payload={"check": "gpu"}
    )
    daily_id = sched.schedule_daily(
        name="Daily Briefing 0800",
        time_hh_mm="08:00",
        handler_type="test_action",
        payload={"type": "briefing"}
    )

    jobs = sched.list_jobs(only_active=True)
    job_ids = [j["id"] for j in jobs]
    assert int_id in job_ids
    assert daily_id in job_ids
    print(f"  [+] Verified active recurring jobs in DB: {len(jobs)} jobs listed.")

    # 4. Cancel job
    cancelled = sched.cancel_job(int_id)
    assert cancelled is True
    active_after = sched.list_jobs(only_active=True)
    assert int_id not in [j["id"] for j in active_after]
    print(f"  [+] Job #{int_id} cancelled cleanly.")
    print("  [✓] BackgroundScheduler tests PASSED.\n")


def test_proactive_automation_manager():
    print("[*] Testing Proactive Automation Manager...")
    mgr = ProactiveAutomationManager()

    # 1. Test Morning Briefing generation
    briefing = mgr.run_morning_briefing()
    assert briefing["status"] == "success"
    assert "Hardware:" in briefing["briefing_text"]
    print("  [+] Proactive morning briefing run verified.")

    # 2. Test Health Monitor
    health = mgr.run_health_monitor()
    assert health["status"] in ("healthy", "warning", "critical")
    print(f"  [+] Proactive health monitor run verified (Status: {health['status'].upper()}).")

    # 3. Test Storage Integrity
    storage = mgr.run_storage_integrity()
    assert "d_free_gb" in storage
    print(f"  [+] Storage integrity verified: {storage['d_free_gb']} GB free on Drive D.")
    print("  [✓] Proactive Automation Manager tests PASSED.\n")


def test_orchestrator_scheduling_integration():
    print("[*] Testing Orchestrator Scheduling Directives...")
    orch = KallyOrchestrator()

    try:
        # 1. Schedule a reminder via conversational command
        res_sched = orch.process("remind me in 10 minutes to verify RTX 3050 thermals")
        assert "Reminder scheduled" in res_sched["response"]
        print(f"  [+] Orchestrator Schedule: {res_sched['response']}")

        # 2. List scheduled jobs via orchestrator
        res_list = orch.process("list scheduled jobs")
        assert "Active scheduled automation jobs" in res_list["response"]
        print(f"  [+] Orchestrator Job Listing verified.")

        # 3. Query notifications via orchestrator
        res_notif = orch.process("unread notifications")
        assert "Recent notifications" in res_notif["response"] or "no unread notifications" in res_notif["response"]
        print(f"  [+] Orchestrator Notifications query verified.")
    finally:
        orch.shutdown()

    print("  [✓] Orchestrator Scheduling integration tests PASSED.\n")


if __name__ == "__main__":
    print("=====================================================================")
    print("   KALLY MILESTONE 6: PROACTIVE AUTOMATION & SCHEDULER VERIFICATION  ")
    print("=====================================================================\n")
    test_notifier()
    test_background_scheduler()
    test_proactive_automation_manager()
    test_orchestrator_scheduling_integration()
    print("=====================================================================")
    print("   ALL MILESTONE 6 PROACTIVE SCHEDULER TESTS COMPLETED (PASS)        ")
    print("=====================================================================")
