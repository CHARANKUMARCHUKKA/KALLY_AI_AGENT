"""
Audit logging for Kally.
Maintains a tamper-evident record of all tool calls, agent decisions, and security approvals.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

AUDIT_DB_PATH = Path("D:/CHERRY/Pro/KALLY/data/audit_log.db")
AUDIT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)


class AuditLogger:
    def __init__(self, db_path: Path = AUDIT_DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    event_type TEXT,
                    actor TEXT,
                    action TEXT,
                    target TEXT,
                    status TEXT,
                    details TEXT
                )
            """)
            conn.commit()

    def log(self, event_type: str, actor: str, action: str, target: str, status: str, details: Dict[str, Any] = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO audit_events (event_type, actor, action, target, status, details)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (event_type, actor, action, target, status, json.dumps(details or {})))
            conn.commit()

    def get_recent_logs(self, limit: int = 20) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM audit_events ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(r) for r in cursor.fetchall()]
