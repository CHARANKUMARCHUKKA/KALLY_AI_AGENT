"""
Memory Agent for Kally.
Specialist agent managing user profile knowledge, project memories,
semantic facts retrieval, and data retention policies.
"""

import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from kally.core.memory import MemoryManager
from kally.config import DATA_DIR
from security.audit import AuditLogger

audit = AuditLogger()


class MemoryAgent:
    def __init__(self, memory_manager: MemoryManager = None):
        self.memory = memory_manager or MemoryManager()

    def execute_directive(self, action: str, parameters: Dict[str, Any] = None) -> Dict[str, Any]:
        params = parameters or {}
        action_clean = action.upper().strip()

        # 1. Remember Fact
        if action_clean in ("REMEMBER_FACT", "SAVE_MEMORY"):
            key = params.get("key", "").strip()
            val = params.get("value", "").strip()
            cat = params.get("category", "general")
            if not key or not val:
                return {"status": "error", "message": "Key and value required to save memory."}
            msg = self.memory.remember_fact(key, val, cat)
            audit.log("MEMORY_ACTION", "MemoryAgent", "REMEMBER_FACT", key, "SUCCESS")
            return {"status": "success", "message": msg}

        # 2. Recall Fact
        if action_clean in ("RECALL_FACT", "GET_MEMORY"):
            key = params.get("key", "").strip()
            val = self.memory.get_fact(key)
            return {"status": "success", "key": key, "value": val}

        # 3. List All Facts
        if action_clean in ("LIST_FACTS", "SHOW_MEMORY"):
            facts = self.memory.list_all_facts()
            return {"status": "success", "facts": facts, "count": len(facts)}

        # 4. Forget / Delete Fact
        if action_clean in ("FORGET_FACT", "DELETE_MEMORY"):
            key = params.get("key", "").strip()
            deleted = self.memory.delete_fact(key)
            audit.log("MEMORY_ACTION", "MemoryAgent", "DELETE_MEMORY", key, "SUCCESS" if deleted else "NOT_FOUND")
            return {"status": "success" if deleted else "not_found", "key": key}

        # 5. Export Memory to Drive D:
        if action_clean in ("EXPORT_MEMORY", "BACKUP_MEMORY"):
            facts = self.memory.list_all_facts()
            notes = self.memory.list_notes(include_completed=True)
            export_path = DATA_DIR / "kally_memory_export.json"
            export_data = {
                "facts": facts,
                "notes": notes,
                "timestamp": str(Path(__file__).stat().st_mtime)
            }
            export_path.write_text(json.dumps(export_data, indent=2), encoding="utf-8")
            audit.log("MEMORY_ACTION", "MemoryAgent", "EXPORT_MEMORY", str(export_path), "SUCCESS")
            return {"status": "success", "file_path": str(export_path)}

        return {"status": "error", "reason": f"Unknown memory directive: '{action}'"}
