"""
Security Policy & Access Control for Kally.
Defines permission levels, allowed directories, and application allowlists.
"""

from enum import Enum
from pathlib import Path
from typing import Set


class RiskLevel(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SecurityPolicy:
    # Applications approved for programmatic launching
    APPROVED_APPLICATIONS = {
        "chrome", "msedge", "edge", "code", "vscode",
        "notepad", "calc", "calculator", "terminal", "wt",
        "powershell", "cmd", "explorer", "taskmgr", "taskmanager",
        "spotify"
    }

    # Directories approved for reading/modifying without system alert (strictly focused on D: drive)
    APPROVED_DIRECTORIES = {
        Path("D:/CHERRY/Pro/KALLY").resolve(),
        Path("D:/CHERRY").resolve(),
        Path("D:/OllamaModels").resolve(),
        Path("D:/").resolve(),
    }

    # Critical actions requiring explicit user confirmation
    CRITICAL_ACTIONS = {
        "DELETE_FILE",
        "OVERWRITE_FILE",
        "CLOSE_APP",
        "TERMINATE_APP",
        "ORGANIZE_FOLDER",
        "REBOOT_PC",
        "SHUTDOWN_PC",
        "LOCK_WORKSTATION",
        "EXECUTE_POWERSHELL",
        "EXECUTE_SCRIPT",
        "EXECUTE_SANDBOX_SCRIPT",
        "KILL_PROCESS",
        "SEND_EMAIL",
        "PURGE_MEMORY"
    }

    @classmethod
    def evaluate_action_risk(cls, action_name: str, target: str = "") -> RiskLevel:
        action_upper = action_name.upper()
        if action_upper in cls.CRITICAL_ACTIONS:
            return RiskLevel.CRITICAL

        if action_upper.startswith("WRITE_") or action_upper.startswith("CREATE_"):
            return RiskLevel.MEDIUM

        return RiskLevel.LOW

    @classmethod
    def is_app_approved(cls, app_name: str) -> bool:
        return app_name.lower().strip() in cls.APPROVED_APPLICATIONS

    @classmethod
    def is_path_approved(cls, path_str: str) -> bool:
        try:
            target = Path(path_str).resolve()
            return any(target == d or d in target.parents for d in cls.APPROVED_DIRECTORIES)
        except Exception:
            return False
