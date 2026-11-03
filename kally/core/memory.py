"""
Persistent memory system for Kally.
Stores user profile facts, preferences, notes, and conversation history using SQLite.
"""

import sqlite3
import json
from contextlib import contextmanager
from typing import List, Dict, Any, Optional
from ..config import Config


class MemoryManager:
    def __init__(self, db_path=None):
        self.db_path = str(db_path or Config.DB_PATH)
        self._init_db()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self):
        with self._conn() as conn:
            cursor = conn.cursor()
            # Facts & Preferences table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT DEFAULT 'general',
                    key TEXT UNIQUE,
                    value TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Notes / Tasks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    content TEXT,
                    tags TEXT,
                    is_completed INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Conversation History
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT,
                    content TEXT,
                    tool_calls TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    # --- Facts & Knowledge ---
    def remember_fact(self, key: str, value: str, category: str = "general") -> str:
        """Stores or updates a persistent personal fact about the user or preferences."""
        with self._conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO facts (category, key, value, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    category = excluded.category,
                    updated_at = CURRENT_TIMESTAMP
            """, (category, key.lower().strip(), value.strip()))
        return f"Stored memory: {key} = {value}"

    def get_fact(self, key: str) -> Optional[str]:
        with self._conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM facts WHERE key = ?", (key.lower().strip(),))
            row = cursor.fetchone()
            return row["value"] if row else None

    def list_all_facts(self) -> List[str]:
        """Returns formatted list of all remembered facts."""
        with self._conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT key, value, category FROM facts ORDER BY updated_at DESC")
            rows = cursor.fetchall()
            return [f"[{r['category'].upper()}] {r['key']}: {r['value']}" for r in rows]

    def delete_fact(self, key: str) -> bool:
        with self._conn() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM facts WHERE key = ?", (key.lower().strip(),))
            return cursor.rowcount > 0

    # --- Notes & Tasks ---
    def add_note(self, title: str, content: str, tags: str = "") -> int:
        with self._conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO notes (title, content, tags)
                VALUES (?, ?, ?)
            """, (title, content, tags))
            return cursor.lastrowid

    def list_notes(self, include_completed: bool = False) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            cursor = conn.cursor()
            if include_completed:
                cursor.execute("SELECT * FROM notes ORDER BY created_at DESC")
            else:
                cursor.execute("SELECT * FROM notes WHERE is_completed = 0 ORDER BY created_at DESC")
            return [dict(r) for r in cursor.fetchall()]

    # --- Conversation History ---
    def save_message(self, role: str, content: str, tool_calls: Optional[Any] = None):
        with self._conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO conversation_history (role, content, tool_calls)
                VALUES (?, ?, ?)
            """, (role, content, json.dumps(tool_calls) if tool_calls else None))

    def get_recent_history(self, limit: int = 15) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT role, content, tool_calls, created_at
                FROM conversation_history
                ORDER BY id DESC LIMIT ?
            """, (limit,))
            rows = cursor.fetchall()
            return [dict(r) for r in reversed(rows)]
