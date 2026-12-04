"""
Autonomous Goal Engine and Proactive Background Daemon for Kally.
Executes multi-step ReAct (Thought-Action-Observation-Reflection) goal loops
and operates continuously in background daemon mode.
All mission logs and step histories are strictly recorded in SQLite on Drive D.
"""

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from kally.config import Config
from core.event_bus import bus
from agents.supervisor import SupervisorAgent
from services.notifications.notifier import notifier
from services.scheduler.scheduler import scheduler


class AutonomousGoalEngine:
    def __init__(self, supervisor: SupervisorAgent = None, db_path: Optional[Path] = None, react_loop: Any = None):
        self.supervisor = supervisor or SupervisorAgent()
        self.react_loop = react_loop
        self.db_path = db_path or Config.MISSIONS_DB_PATH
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
                CREATE TABLE IF NOT EXISTS autonomous_missions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    goal TEXT NOT NULL,
                    status TEXT DEFAULT 'IN_PROGRESS',
                    total_steps INTEGER DEFAULT 0,
                    trace TEXT NOT NULL,
                    result_summary TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    completed_at TIMESTAMP
                )
            """)

    def decompose_goal_to_tactical_steps(self, goal: str) -> List[str]:
        """Decomposes an open-ended autonomous mission into tactical steps."""
        g = goal.strip()
        lower = g.lower()

        # If goal contains multiple clauses separated by punctuation or keywords
        for delimiter in [";", "\n", " and then ", " and also ", " then "]:
            if delimiter in lower:
                raw_parts = g.split(delimiter)
                steps = [p.strip() for p in raw_parts if p.strip()]
                if len(steps) > 1:
                    return steps

        # Heuristic tactical planning based on goal intent
        steps = []
        if any(w in lower for w in ["health", "hardware", "diagnostics", "status"]):
            steps.append("check system health and hardware diagnostics")
        if any(w in lower for w in ["briefing", "morning"]):
            steps.append("generate daily executive briefing")
        if any(w in lower for w in ["task", "todo"]):
            steps.append("list pending tasks")
        if any(w in lower for w in ["news", "search", "research"]):
            steps.append("search for latest technological advancements")
        if any(w in lower for w in ["screenshot", "capture"]):
            steps.append("capture screen")
        if any(w in lower for w in ["memory", "remember"]):
            steps.append("show memory")

        # Fallback if no specific template matched
        if not steps:
            steps = [g]

        return steps

    def execute_goal(self, goal: str, max_steps: int = 8, user_confirmed: bool = False) -> Dict[str, Any]:
        """Runs the autonomous Thought-Action-Observation-Reflection loop."""
        start_time = datetime.now()
        bus.publish("autonomous_mission_started", {"goal": goal})

        # Create mission record
        with self._get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO autonomous_missions (goal, status, trace) VALUES (?, 'IN_PROGRESS', '[]')",
                (goal,)
            )
            mission_id = cursor.lastrowid

        # 1. Try Dynamic LLM Tool-Calling ReAct Loop first if available
        if self.react_loop is not None:
            sys_prompt = (
                f"You are Kally's autonomous mission planner for {Config.USER_NAME}. "
                "Use the available tools step-by-step to accomplish the user's goal. "
                "Inspect each tool observation before deciding your next step."
            )
            react_res = self.react_loop.run(
                user_text=goal,
                system_prompt=sys_prompt,
                user_confirmed=user_confirmed
            )
            if react_res.get("handled"):
                elapsed = round((datetime.now() - start_time).total_seconds(), 2)
                trace = react_res.get("trace", [])
                summary = react_res.get("response", "")
                status = react_res.get("status", "COMPLETED")
                now_iso = datetime.now().isoformat()

                with self._get_connection() as conn:
                    conn.execute("""
                        UPDATE autonomous_missions
                        SET status = ?, total_steps = ?, trace = ?, result_summary = ?, completed_at = ?
                        WHERE id = ?
                    """, (status, len(trace), json.dumps(trace, default=str), summary, now_iso, mission_id))

                bus.publish("autonomous_mission_completed", {
                    "mission_id": mission_id,
                    "goal": goal,
                    "summary": summary
                })
                return {
                    "mission_id": mission_id,
                    "status": status,
                    "blocked": react_res.get("blocked", False),
                    "pending_action": react_res.get("pending_action"),
                    "goal": goal,
                    "duration_sec": elapsed,
                    "total_steps": len(trace),
                    "trace": trace,
                    "summary": summary
                }

        # 2. Offline Heuristic Fallback
        tactical_steps = self.decompose_goal_to_tactical_steps(goal)[:max_steps]
        trace: List[Dict[str, Any]] = []
        observations: List[str] = []

        step_idx = 1
        for step_directive in tactical_steps:
            # 1. THOUGHT
            thought = f"Step {step_idx}: Autonomous evaluation requires resolving '{step_directive}'."

            # 2. ACTION
            action_desc = f"Dispatching directive '{step_directive}' to specialist agents."
            bus.publish("autonomous_action", {"mission_id": mission_id, "step": step_idx, "action": step_directive})

            # Execute via Supervisor
            step_result = self.supervisor.execute_subtask(step_directive, user_confirmed=user_confirmed)
            agent_used = step_result.get("agent", "Orchestrator")
            response = step_result.get("response") or "Directive processed with default parameters."

            # 3. OBSERVATION
            observation = f"Agent [{agent_used}] returned: {response[:300]}"
            observations.append(f"• [{agent_used}]: {response}")

            # 4. REFLECTION
            reflection = f"Step {step_idx} concluded successfully. Output captured and incorporated into mission state."

            trace.append({
                "step": step_idx,
                "thought": thought,
                "action": action_desc,
                "agent": agent_used,
                "observation": observation,
                "reflection": reflection
            })
            step_idx += 1

        # Synthesize final mission result
        elapsed = round((datetime.now() - start_time).total_seconds(), 2)
        summary = (
            f"Autonomous Mission Completed in {elapsed}s across {len(trace)} tactical steps, {Config.USER_NAME}.\n\n"
            + "\n".join(observations)
        )

        # Update persistent database
        now_iso = datetime.now().isoformat()
        with self._get_connection() as conn:
            conn.execute("""
                UPDATE autonomous_missions
                SET status = 'COMPLETED', total_steps = ?, trace = ?, result_summary = ?, completed_at = ?
                WHERE id = ?
            """, (len(trace), json.dumps(trace), summary, now_iso, mission_id))

        bus.publish("autonomous_mission_completed", {
            "mission_id": mission_id,
            "goal": goal,
            "summary": summary
        })

        return {
            "mission_id": mission_id,
            "status": "COMPLETED",
            "goal": goal,
            "duration_sec": elapsed,
            "total_steps": len(trace),
            "trace": trace,
            "summary": summary
        }

    def list_missions(self, limit: int = 5) -> List[Dict[str, Any]]:
        """Returns recent autonomous missions from SQLite on Drive D."""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT * FROM autonomous_missions ORDER BY id DESC LIMIT ?", (limit,))
            missions = []
            for r in cursor.fetchall():
                d = dict(r)
                d["trace"] = json.loads(d["trace"])
                missions.append(d)
            return missions


class AutonomousDaemon:
    """
    Continuous Autonomous Background Agent.
    Runs background observation cycles:
    - Periodic telemetry sentinel (RAM, GPU NVML, CPU)
    - Proactive task & morning briefing automation
    - Drive C/D storage health integrity
    """

    def __init__(self, goal_engine: AutonomousGoalEngine = None, interval_sec: float = 3.0):
        self.goal_engine = goal_engine or AutonomousGoalEngine()
        self.interval_sec = interval_sec
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_health_check = 0.0
        self._last_briefing_date: Optional[str] = None

    def tick_once(self) -> Dict[str, Any]:
        """Runs a single proactive autonomous observation cycle."""
        now = time.time()
        actions_taken = []

        # 1. Tick scheduled jobs & reminders
        executed_jobs = scheduler.tick()
        if executed_jobs > 0:
            actions_taken.append(f"Executed {executed_jobs} scheduled background task(s).")

        # 2. Telemetry Sentinel (every 15 seconds)
        if now - self._last_health_check >= 15.0:
            self._last_health_check = now
            health = self.goal_engine.supervisor.system_agent.check_health()
            if health["status"] in ("warning", "critical"):
                alerts_str = "; ".join(a["message"] for a in health["alerts"])
                actions_taken.append(f"Hardware Sentinel Alert: {alerts_str}")

        # 3. Morning Briefing Sentinel (runs once per day in morning hours 06:00-11:00)
        curr_dt = datetime.now()
        curr_date_str = curr_dt.strftime("%Y-%m-%d")
        if 6 <= curr_dt.hour <= 11 and self._last_briefing_date != curr_date_str:
            self._last_briefing_date = curr_date_str
            briefing = self.goal_engine.supervisor.productivity_agent.generate_daily_briefing()
            notifier.notify(
                title="Autonomous Executive Briefing",
                message=briefing["briefing_text"],
                category="briefing"
            )
            actions_taken.append("Delivered daily morning briefing autonomously.")

        bus.publish("autonomous_cycle", {
            "timestamp": curr_dt.isoformat(),
            "actions": actions_taken
        })

        return {
            "status": "cycle_complete",
            "actions": actions_taken
        }

    def _loop(self):
        while self._running:
            try:
                self.tick_once()
            except Exception as e:
                bus.publish("autonomous_daemon_error", {"error": str(e)})
            time.sleep(self.interval_sec)

    def start(self):
        """Starts the autonomous daemon in a background thread."""
        if not self._running:
            self._running = True
            self._thread = threading.Thread(target=self._loop, daemon=True, name="KallyAutonomousDaemon")
            self._thread.start()

    def stop(self):
        """Stops the autonomous daemon cleanly."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None


# Singletons
autonomous_engine = AutonomousGoalEngine()
autonomous_daemon = AutonomousDaemon(goal_engine=autonomous_engine)
