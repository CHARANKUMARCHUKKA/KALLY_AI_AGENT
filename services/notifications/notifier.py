"""
Notification Engine for Kally.
Handles proactive desktop alerts, audio announcements, and persistent offline notification queue.
All notifications are strictly stored in SQLite on Drive D.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from kally.config import Config
from core.event_bus import bus


class Notifier:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or Config.SCHEDULES_DB_PATH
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
                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    level TEXT DEFAULT 'info',
                    is_read INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def notify(self, title: str, message: str, category: str = "general", level: str = "info") -> Dict[str, Any]:
        """Dispatches an alert and commits it to persistent storage."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO notifications (title, message, category, level, is_read) VALUES (?, ?, ?, ?, 0)",
                (title, message, category, level)
            )
            notif_id = cursor.lastrowid

        payload = {
            "id": notif_id,
            "title": title,
            "message": message,
            "category": category,
            "level": level,
            "timestamp": datetime.now().isoformat()
        }

        # Broadcast via event bus
        bus.publish("notification_delivered", payload)

        return {"status": "success", "notification": payload}

    def get_unread(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Retrieves unread notifications."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM notifications WHERE is_read = 0 ORDER BY id DESC LIMIT ?",
                (limit,)
            )
            return [dict(r) for r in cursor.fetchall()]

    def mark_all_read(self) -> int:
        """Marks all pending notifications as read."""
        with self._get_connection() as conn:
            cursor = conn.execute("UPDATE notifications SET is_read = 1 WHERE is_read = 0")
            return cursor.rowcount


notifier = Notifier()
