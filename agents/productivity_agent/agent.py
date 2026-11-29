"""
Productivity Agent for Kally.
Manages personal tasks, todo items, deadlines, and generates daily executive briefings.
All task data is persistently stored in SQLite on Drive D.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from kally.config import Config
from kally.tools.web_tools import WebTools
from integrations.windows.system_controller import system_controller


class ProductivityAgent:
    def __init__(self, db_path: Optional[Path] = None):
        self.name = "ProductivityAgent"
        self.db_path = db_path or Config.TASKS_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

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
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    priority TEXT DEFAULT 'normal',
                    status TEXT DEFAULT 'pending',
                    due_date TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    completed_at TIMESTAMP
                )
            """)

    def add_task(self, title: str, priority: str = "normal", due_date: Optional[str] = None) -> Dict[str, Any]:
        """Adds a new task to the local database."""
        pri = priority.lower() if priority.lower() in ("low", "normal", "high", "urgent") else "normal"
        with self._get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO tasks (title, priority, status, due_date) VALUES (?, ?, 'pending', ?)",
                (title.strip(), pri, due_date)
            )
            task_id = cursor.lastrowid

        return {
            "status": "success",
            "task_id": task_id,
            "title": title.strip(),
            "priority": pri,
            "due_date": due_date
        }

    def list_tasks(self, status: str = "pending") -> List[Dict[str, Any]]:
        """Lists tasks by status ('pending', 'completed', 'all')."""
        with self._get_connection() as conn:
            if status.lower() == "all":
                cursor = conn.execute("SELECT * FROM tasks ORDER BY id DESC")
            else:
                cursor = conn.execute("SELECT * FROM tasks WHERE status = ? ORDER BY id DESC", (status.lower(),))
            rows = cursor.fetchall()
            return [dict(r) for r in rows]

    def complete_task(self, task_id: int) -> Dict[str, Any]:
        """Marks a task as completed."""
        now = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.execute(
                "UPDATE tasks SET status = 'completed', completed_at = ? WHERE id = ?",
                (now, task_id)
            )
            affected = cursor.rowcount

        return {
            "status": "success" if affected > 0 else "not_found",
            "task_id": task_id,
            "completed": affected > 0
        }

    def delete_task(self, task_id: int) -> Dict[str, Any]:
        """Removes a task from the database."""
        with self._get_connection() as conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            affected = cursor.rowcount

        return {
            "status": "success" if affected > 0 else "not_found",
            "task_id": task_id,
            "deleted": affected > 0
        }

    def generate_daily_briefing(self) -> Dict[str, Any]:
        """Synthesizes an executive daily briefing with tasks, telemetry, and time."""
        curr_time = WebTools.get_current_time()
        telemetry = system_controller.get_system_telemetry()
        pending_tasks = self.list_tasks(status="pending")
        high_pri = [t for t in pending_tasks if t["priority"] in ("high", "urgent")]

        # Header
        greeting = f"Good day, {Config.USER_NAME}. Here is your executive status briefing for {curr_time}."

        # Telemetry
        gpu_info = telemetry.get("gpu", {})
        gpu_snippet = f" | RTX 3050: {gpu_info.get('temperature_c', 45)}°C" if gpu_info else ""
        sys_status = (
            f"Hardware: CPU {telemetry.get('cpu_percent')}% | RAM {telemetry.get('ram_percent')}% "
            f"| Drive D: {telemetry.get('primary_disk_d_free_gb')} GB free{gpu_snippet}"
        )

        # Tasks
        task_count = len(pending_tasks)
        if task_count == 0:
            task_summary = "You have no pending tasks in your queue. All items are clear."
        else:
            task_lines = [f"- [{t['priority'].upper()}] {t['title']}" for t in pending_tasks[:5]]
            task_summary = f"You have {task_count} pending task(s):\n" + "\n".join(task_lines)

        full_text = f"{greeting}\n\n{sys_status}\n\n{task_summary}"

        return {
            "status": "success",
            "timestamp": curr_time,
            "pending_count": task_count,
            "high_priority_count": len(high_pri),
            "telemetry": telemetry,
            "briefing_text": full_text
        }

    def execute_directive(self, directive: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Standard Kally agent directive executor."""
        params = params or {}
        d = directive.upper()

        if d == "ADD_TASK":
            title = params.get("title", "")
            priority = params.get("priority", "normal")
            due_date = params.get("due_date")
            return self.add_task(title, priority, due_date)

        elif d == "LIST_TASKS":
            status = params.get("status", "pending")
            tasks = self.list_tasks(status)
            return {"status": "success", "count": len(tasks), "tasks": tasks}

        elif d == "COMPLETE_TASK":
            task_id = int(params.get("task_id", 0))
            return self.complete_task(task_id)

        elif d == "DELETE_TASK":
            task_id = int(params.get("task_id", 0))
            return self.delete_task(task_id)

        elif d == "DAILY_BRIEFING":
            return self.generate_daily_briefing()

        return {
            "status": "error",
            "message": f"Unknown directive '{directive}' for ProductivityAgent."
        }
