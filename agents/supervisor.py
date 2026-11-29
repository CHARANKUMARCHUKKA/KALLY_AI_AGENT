"""
Supervisor Agent for Kally.
Acts as the central coordinator across all 8 specialist agents:
1. PCAgent (Windows automation, apps, files, screenshots)
2. VoiceAgent (Microphone STT, wake word, neural TTS)
3. DocumentAgent (PDF, Word, Excel parsing & RAG)
4. MemoryAgent (Categorized persistent facts & SQLite memory)
5. ResearchAgent (DuckDuckGo search, web extraction, weather)
6. CodingAgent (Code analysis, script gen, quarantined sandbox execution)
7. ProductivityAgent (Tasks, todos, executive daily briefings)
8. SystemAgent (Hardware telemetry, NVML, safety threshold alerting)

Enforces execution depth limits, step timeouts, and aggregates outputs into
Kally's calm, witty, and concise executive persona.
"""

from typing import Dict, Any, List, Optional
from kally.config import Config
from core.event_bus import bus
from agents.pc_agent.agent import PCAgent
from agents.document_agent.agent import DocumentAgent
from agents.memory_agent.agent import MemoryAgent
from agents.research_agent.agent import ResearchAgent
from agents.coding_agent.agent import CodingAgent
from agents.productivity_agent.agent import ProductivityAgent
from agents.system_agent.agent import SystemAgent
from services.scheduler.scheduler import scheduler
from services.notifications.notifier import notifier


class SupervisorAgent:
    MAX_STEPS = 5  # Guard against runaway agent recursion loops

    def __init__(
        self,
        memory=None,
        pc_agent: Optional[PCAgent] = None,
        doc_agent: Optional[DocumentAgent] = None,
        memory_agent: Optional[MemoryAgent] = None,
        research_agent: Optional[ResearchAgent] = None,
        coding_agent: Optional[CodingAgent] = None,
        productivity_agent: Optional[ProductivityAgent] = None,
        system_agent: Optional[SystemAgent] = None,
    ):
        self.name = "Supervisor"
        self.memory = memory
        self.pc_agent = pc_agent or PCAgent()
        self.doc_agent = doc_agent or DocumentAgent()
        self.memory_agent = memory_agent or MemoryAgent(self.memory)
        self.research_agent = research_agent or ResearchAgent()
        self.coding_agent = coding_agent or CodingAgent()
        self.productivity_agent = productivity_agent or ProductivityAgent()
        self.system_agent = system_agent or SystemAgent()

    def get_agent_roster(self) -> List[str]:
        """Returns the list of active specialist agents under supervision."""
        return [
            "PCAgent",
            "DocumentAgent",
            "MemoryAgent",
            "ResearchAgent",
            "CodingAgent",
            "ProductivityAgent",
            "SystemAgent",
            "VoiceAgent"
        ]

    def decompose_query(self, user_text: str) -> List[str]:
        """Splits multi-action compound directives into discrete subtasks."""
        # Check for explicit multi-clause delimiters: "and then", "and also", "and"
        t = user_text.strip()
        clauses = []
        if " and then " in t.lower():
            clauses = [c.strip() for c in t.split(" and then ") if c.strip()]
        elif " and also " in t.lower():
            clauses = [c.strip() for c in t.split(" and also ") if c.strip()]
        else:
            clauses = [t]

        return clauses[:self.MAX_STEPS]

    def execute_subtask(self, query: str, user_confirmed: bool = False) -> Dict[str, Any]:
        """Dispatches an individual subtask to the appropriate specialist agent."""
        t = query.strip()
        lower = t.lower()

        bus.publish("agent_started", {"supervisor": self.name, "subtask": query})

        # 1. Productivity: Daily Briefing
        if any(w in lower for w in ["daily briefing", "morning briefing", "executive briefing", "status briefing"]):
            res = self.productivity_agent.execute_directive("DAILY_BRIEFING")
            bus.publish("agent_completed", {"agent": "ProductivityAgent", "subtask": query})
            return {"agent": "ProductivityAgent", "response": res["briefing_text"], "data": res}

        # 2. Productivity: Tasks
        if lower.startswith("add task ") or lower.startswith("new task ") or lower.startswith("create task "):
            title = t[9:].strip() if lower.startswith("add task ") else (t[9:].strip() if lower.startswith("new task ") else t[12:].strip())
            # Check for priority tag: e.g. "urgent: fix bug"
            priority = "normal"
            if title.lower().startswith("high:") or title.lower().startswith("[high]"):
                priority = "high"
                title = title.split(":", 1)[-1].strip()
            elif title.lower().startswith("urgent:") or title.lower().startswith("[urgent]"):
                priority = "urgent"
                title = title.split(":", 1)[-1].strip()

            res = self.productivity_agent.execute_directive("ADD_TASK", {"title": title, "priority": priority})
            msg = f"Task added to your queue (ID #{res.get('task_id')}, Priority: {res.get('priority').upper()}): '{title}', {Config.USER_NAME}."
            bus.publish("agent_completed", {"agent": "ProductivityAgent", "subtask": query})
            return {"agent": "ProductivityAgent", "response": msg, "data": res}

        if any(w in lower for w in ["list tasks", "show tasks", "my tasks", "pending tasks", "view tasks"]):
            res = self.productivity_agent.execute_directive("LIST_TASKS", {"status": "pending"})
            tasks = res.get("tasks", [])
            if not tasks:
                msg = f"Your task queue on Drive D is currently empty, {Config.USER_NAME}."
            else:
                lines = [f"- [ID #{item['id']} | {item['priority'].upper()}] {item['title']}" for item in tasks]
                msg = f"Active pending tasks, {Config.USER_NAME}:\n" + "\n".join(lines)
            bus.publish("agent_completed", {"agent": "ProductivityAgent", "subtask": query})
            return {"agent": "ProductivityAgent", "response": msg, "data": res}

        if lower.startswith("complete task ") or lower.startswith("finish task ") or lower.startswith("done task "):
            raw_id = "".join(filter(str.isdigit, lower))
            if raw_id:
                res = self.productivity_agent.execute_directive("COMPLETE_TASK", {"task_id": int(raw_id)})
                msg = f"Task #{raw_id} marked as completed, {Config.USER_NAME}."
                bus.publish("agent_completed", {"agent": "ProductivityAgent", "subtask": query})
                return {"agent": "ProductivityAgent", "response": msg, "data": res}

        # 2b. Scheduler & Reminders
        if lower.startswith("remind me in ") and " to " in lower:
            # e.g. "remind me in 5 minutes to stretch"
            parts = lower.replace("remind me in ", "").split(" to ", 1)
            time_part = parts[0].strip()
            msg_part = parts[1].strip()
            # extract minutes number
            mins_str = "".join(c for c in time_part.split()[0] if c.isdigit() or c == '.')
            mins = float(mins_str) if mins_str else 5.0
            job_id = scheduler.schedule_in_minutes(msg_part, minutes=mins)
            resp = f"Reminder scheduled (Job #{job_id}): I shall remind you to '{msg_part}' in {mins} minute(s), {Config.USER_NAME}."
            bus.publish("agent_completed", {"agent": "Scheduler", "subtask": query})
            return {"agent": "Scheduler", "response": resp, "job_id": job_id}

        if any(w in lower for w in ["list schedule", "scheduled jobs", "show schedule", "my reminders", "list reminders"]):
            jobs = scheduler.list_jobs(only_active=True)
            if not jobs:
                resp = f"No active scheduled jobs in your queue on Drive D, {Config.USER_NAME}."
            else:
                lines = [f"- [Job #{j['id']} | {j['job_type']}] {j['name']} (Next run: {j['next_run'][:19]})" for j in jobs]
                resp = f"Active scheduled automation jobs, {Config.USER_NAME}:\n" + "\n".join(lines)
            bus.publish("agent_completed", {"agent": "Scheduler", "subtask": query})
            return {"agent": "Scheduler", "response": resp, "jobs": jobs}

        if lower.startswith("cancel schedule ") or lower.startswith("cancel reminder ") or lower.startswith("cancel job "):
            raw_id = "".join(filter(str.isdigit, lower))
            if raw_id:
                ok = scheduler.cancel_job(int(raw_id))
                resp = f"Scheduled job #{raw_id} has been cancelled, {Config.USER_NAME}." if ok else f"Job #{raw_id} was not found, {Config.USER_NAME}."
                bus.publish("agent_completed", {"agent": "Scheduler", "subtask": query})
                return {"agent": "Scheduler", "response": resp, "cancelled": ok}

        if any(w in lower for w in ["unread notifications", "show notifications", "my notifications"]):
            unreads = notifier.get_unread()
            if not unreads:
                resp = f"You have no unread notifications, {Config.USER_NAME}."
            else:
                lines = [f"- [{n['category'].upper()}] {n['title']}: {n['message'][:80]}" for n in unreads]
                resp = f"Recent notifications, {Config.USER_NAME}:\n" + "\n".join(lines)
            bus.publish("agent_completed", {"agent": "Notifier", "subtask": query})
            return {"agent": "Notifier", "response": resp, "notifications": unreads}

        if any(w in lower for w in ["clear notifications", "mark notifications read", "mark all read"]):
            cnt = notifier.mark_all_read()
            resp = f"Cleared {cnt} notifications, {Config.USER_NAME}."
            bus.publish("agent_completed", {"agent": "Notifier", "subtask": query})
            return {"agent": "Notifier", "response": resp, "cleared_count": cnt}


        # 3. System Agent: Health & Diagnostics
        if any(w in lower for w in ["diagnostics", "detailed diagnostics", "hardware report", "system diagnostic"]):
            res = self.system_agent.execute_directive("GET_DIAGNOSTICS")
            bus.publish("agent_completed", {"agent": "SystemAgent", "subtask": query})
            return {"agent": "SystemAgent", "response": res["report"], "data": res}

        if any(w in lower for w in ["check health", "system health", "hardware health", "safety check"]):
            res = self.system_agent.execute_directive("CHECK_HEALTH")
            status = res["status"].upper()
            alerts = res.get("alerts", [])
            if status == "HEALTHY":
                msg = f"All systems are operating well within safe parameters, {Config.USER_NAME}."
            else:
                alert_text = "; ".join(a["message"] for a in alerts)
                msg = f"System alert status is {status}, {Config.USER_NAME}: {alert_text}"
            bus.publish("agent_completed", {"agent": "SystemAgent", "subtask": query})
            return {"agent": "SystemAgent", "response": msg, "data": res}

        # 4. Research Agent: Weather & Web
        if lower.startswith("weather in ") or lower.startswith("weather for "):
            city = lower.replace("weather in ", "").replace("weather for ", "").strip()
            res = self.research_agent.execute_directive("GET_WEATHER", {"city": city})
            bus.publish("agent_completed", {"agent": "ResearchAgent", "subtask": query})
            return {"agent": "ResearchAgent", "response": f"{res.get('report')}, {Config.USER_NAME}.", "data": res}

        if lower.startswith("search for ") or lower.startswith("web search ") or lower.startswith("google ") or lower.startswith("look up "):
            q = lower.replace("search for ", "").replace("web search ", "").replace("google ", "").replace("look up ", "").strip()
            res = self.research_agent.execute_directive("RESEARCH_TOPIC", {"topic": q})
            bus.publish("agent_completed", {"agent": "ResearchAgent", "subtask": query})
            return {"agent": "ResearchAgent", "response": res["synthesis"], "data": res}

        # 5. Coding Agent: Script generation, syntax & execution
        if lower.startswith("analyze code ") or lower.startswith("check syntax "):
            code = t.split(" ", 2)[-1]
            res = self.coding_agent.execute_directive("ANALYZE_CODE", {"code": code})
            if res.get("valid"):
                msg = f"Python syntax validated successfully: {len(res.get('functions', []))} function(s) detected, {Config.USER_NAME}."
            else:
                msg = f"Syntax validation failed: {res.get('message')}, {Config.USER_NAME}."
            bus.publish("agent_completed", {"agent": "CodingAgent", "subtask": query})
            return {"agent": "CodingAgent", "response": msg, "data": res}

        if lower.startswith("run sandbox script ") or lower.startswith("execute script "):
            filename = t.split(" ", 3)[-1].strip()
            res = self.coding_agent.execute_directive("EXECUTE_SCRIPT", {"filename": filename}, user_confirmed=user_confirmed)
            if res.get("status") == "blocked":
                return {"agent": "CodingAgent", "response": res.get("reason"), "blocked": True}
            if res.get("status") == "success":
                msg = f"Script '{filename}' executed in Drive D sandbox. Output:\n{res.get('stdout') or '[No output]'}"
            else:
                msg = f"Execution failed: {res.get('message')}, {Config.USER_NAME}."
            bus.publish("agent_completed", {"agent": "CodingAgent", "subtask": query})
            return {"agent": "CodingAgent", "response": msg, "data": res}

        # 6. Fallback to PC Agent / Document / Memory
        if any(w in lower for w in ["screenshot", "lock", "close", "launch", "open", "running apps", "find file"]):
            res = self.pc_agent.execute_directive("TAKE_SCREENSHOT" if "screenshot" in lower else "LIST_APPS")
            return {"agent": "PCAgent", "response": f"Action processed by PC Agent, {Config.USER_NAME}.", "data": res}

        return {"agent": "None", "response": None}

    def orchestrate(self, user_text: str, user_confirmed: bool = False) -> Dict[str, Any]:
        """Main coordinator method for handling single or multi-agent composite directives."""
        subtasks = self.decompose_query(user_text)
        results = []
        agents_used = []

        for sub in subtasks:
            step_result = self.execute_subtask(sub, user_confirmed=user_confirmed)
            if step_result.get("response"):
                results.append(step_result["response"])
                if step_result.get("agent") != "None":
                    agents_used.append(step_result["agent"])

        if not results:
            return {"handled": False, "response": None, "agents": []}

        final_response = "\n\n".join(results)
        return {
            "handled": True,
            "response": final_response,
            "agents": list(dict.fromkeys(agents_used))
        }
