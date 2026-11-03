"""
Task Planner for Kally.
Decomposes complex, multi-action directives into sequential execution plans.
"""

from typing import List, Dict, Any
from pydantic import BaseModel


class SubTask(BaseModel):
    task_id: int
    intent: str
    target: str
    parameters: Dict[str, Any] = {}
    is_critical: bool = False


class TaskPlanner:
    @staticmethod
    def plan(directive: str) -> List[SubTask]:
        """Simple deterministic and heuristic intent parser."""
        directive_lower = directive.lower().strip()
        tasks: List[SubTask] = []

        # Split on conjunctions
        parts = [p.strip() for p in directive_lower.replace(" and then ", " and ").replace(" & ", " and ").split(" and ")]

        for idx, part in enumerate(parts, 1):
            if "status" in part or "telemetry" in part or "stats" in part:
                tasks.append(SubTask(task_id=idx, intent="GET_TELEMETRY", target="system"))
            elif "screenshot" in part or "capture screen" in part:
                tasks.append(SubTask(task_id=idx, intent="TAKE_SCREENSHOT", target="screen"))
            elif part.startswith("open ") or part.startswith("launch "):
                app = part.replace("open ", "").replace("launch ", "").strip()
                tasks.append(SubTask(task_id=idx, intent="OPEN_APP", target=app, parameters={"app_name": app}))
            elif "lock" in part and ("pc" in part or "workstation" in part or "screen" in part):
                tasks.append(SubTask(task_id=idx, intent="LOCK_WORKSTATION", target="workstation", is_critical=True))
            else:
                tasks.append(SubTask(task_id=idx, intent="GENERAL_QUERY", target=part, parameters={"query": part}))

        return tasks
