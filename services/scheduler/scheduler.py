"""
Background Scheduler & Proactive Automation Engine for Kally.
Runs on Drive D with persistent SQLite job tracking.
Handles recurring intervals, daily morning briefings, and one-off reminders.
"""

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from kally.config import Config
from core.event_bus import bus
from services.notifications.notifier import notifier


class BackgroundScheduler:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or Config.SCHEDULES_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._handlers: Dict[str, Callable[[Dict[str, Any]], None]] = {}
        self._init_db()

        # Register default handlers
        self.register_handler("notification", self._handle_notification_job)

    @contextmanager
    def _get_connection(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self):
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS scheduled_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    job_type TEXT NOT NULL,
                    handler_type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    trigger_time TEXT,
                    interval_sec INTEGER DEFAULT 0,
                    next_run TIMESTAMP NOT NULL,
                    last_run TIMESTAMP,
                    enabled INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def register_handler(self, handler_type: str, func: Callable[[Dict[str, Any]], None]):
        """Registers a named callback for handling scheduled events."""
        with self._lock:
            self._handlers[handler_type] = func

    def _handle_notification_job(self, payload: Dict[str, Any]):
        title = payload.get("title", "Kally Reminder")
        message = payload.get("message", "A scheduled event has triggered.")
        level = payload.get("level", "info")
        notifier.notify(title=title, message=message, category="scheduler", level=level)

    def schedule_once(self, name: str, run_at: datetime, handler_type: str, payload: Dict[str, Any]) -> int:
        """Schedules a one-off job to execute at a specific future time."""
        run_str = run_at.isoformat()
        with self._get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO scheduled_jobs (name, job_type, handler_type, payload, trigger_time, next_run)
                VALUES (?, 'ONCE', ?, ?, ?, ?)
            """, (name, handler_type, json.dumps(payload), run_str, run_str))
            return cursor.lastrowid

    def schedule_in_minutes(self, message: str, minutes: float, title: str = "Scheduled Reminder") -> int:
        """Convenience method for setting a reminder N minutes from now."""
        run_at = datetime.now() + timedelta(minutes=minutes)
        return self.schedule_once(
            name=f"Reminder: {message[:30]}",
            run_at=run_at,
            handler_type="notification",
            payload={"title": title, "message": message}
        )

    def schedule_daily(self, name: str, time_hh_mm: str, handler_type: str, payload: Dict[str, Any]) -> int:
        """Schedules a daily recurring job at a fixed time (e.g. '08:00')."""
        now = datetime.now()
        hour, minute = map(int, time_hh_mm.split(":"))
        target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)

        with self._get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO scheduled_jobs (name, job_type, handler_type, payload, trigger_time, next_run)
                VALUES (?, 'DAILY', ?, ?, ?, ?)
            """, (name, handler_type, json.dumps(payload), time_hh_mm, target.isoformat()))
            return cursor.lastrowid

    def schedule_interval(self, name: str, interval_sec: int, handler_type: str, payload: Dict[str, Any]) -> int:
        """Schedules an ongoing interval job (e.g. every 300 seconds)."""
        next_run = (datetime.now() + timedelta(seconds=interval_sec)).isoformat()
        with self._get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO scheduled_jobs (name, job_type, handler_type, payload, interval_sec, next_run)
                VALUES (?, 'INTERVAL', ?, ?, ?, ?)
            """, (name, handler_type, json.dumps(payload), interval_sec, next_run))
            return cursor.lastrowid

    def list_jobs(self, only_active: bool = True) -> List[Dict[str, Any]]:
        """Returns all registered jobs."""
        with self._get_connection() as conn:
            query = "SELECT * FROM scheduled_jobs"
            if only_active:
                query += " WHERE enabled = 1"
            query += " ORDER BY next_run ASC"
            cursor = conn.execute(query)
            jobs = []
            for r in cursor.fetchall():
                d = dict(r)
                d["payload"] = json.loads(d["payload"])
                jobs.append(d)
            return jobs

    def cancel_job(self, job_id: int) -> bool:
        """Disables or cancels a scheduled job."""
        with self._get_connection() as conn:
            cursor = conn.execute("UPDATE scheduled_jobs SET enabled = 0 WHERE id = ?", (job_id,))
            return cursor.rowcount > 0

    def tick(self) -> int:
        """Evaluates pending jobs and executes those whose next_run <= now."""
        now = datetime.now()
        now_str = now.isoformat()
        executed_count = 0

        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM scheduled_jobs
                WHERE enabled = 1 AND next_run <= ?
            """, (now_str,))
            due_jobs = [dict(r) for r in cursor.fetchall()]

        for job in due_jobs:
            handler_type = job["handler_type"]
            payload = json.loads(job["payload"])
            handler = self._handlers.get(handler_type)

            try:
                if handler:
                    handler(payload)
                bus.publish("job_executed", {"id": job["id"], "name": job["name"]})
            except Exception as e:
                bus.publish("job_error", {"id": job["id"], "name": job["name"], "error": str(e)})

            # Update next run or disable if ONCE
            with self._get_connection() as conn:
                if job["job_type"] == "ONCE":
                    conn.execute("UPDATE scheduled_jobs SET enabled = 0, last_run = ? WHERE id = ?", (now_str, job["id"]))
                elif job["job_type"] == "INTERVAL":
                    sec = job["interval_sec"] or 60
                    next_dt = now + timedelta(seconds=sec)
                    conn.execute("UPDATE scheduled_jobs SET next_run = ?, last_run = ? WHERE id = ?", (next_dt.isoformat(), now_str, job["id"]))
                elif job["job_type"] == "DAILY":
                    next_dt = now + timedelta(days=1)
                    conn.execute("UPDATE scheduled_jobs SET next_run = ?, last_run = ? WHERE id = ?", (next_dt.isoformat(), now_str, job["id"]))

            executed_count += 1

        return executed_count

    def _loop(self):
        while self._running:
            try:
                self.tick()
            except Exception:
                pass
            time.sleep(1.0)

    def start(self):
        """Starts background scheduler thread."""
        with self._lock:
            if not self._running:
                self._running = True
                self._thread = threading.Thread(target=self._loop, daemon=True, name="KallyScheduler")
                self._thread.start()

    def stop(self):
        """Stops background scheduler thread."""
        with self._lock:
            self._running = False
            if self._thread:
                self._thread.join(timeout=2.0)
                self._thread = None


# Global singleton instance
scheduler = BackgroundScheduler()
