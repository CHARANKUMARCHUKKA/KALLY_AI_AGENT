"""
Tool registry and execution engine for Kally.
Exposes tools to LLM function calling (OpenAI/Ollama JSON schema)
and enforces SecurityPolicy + ApprovalGate on critical tool executions.
"""

from typing import Dict, Any, List, Callable
from .system_tools import SystemTools
from .web_tools import WebTools
from ..core.memory import MemoryManager
from security.approvals import ApprovalGate
from security.policy import SecurityPolicy, RiskLevel


class ToolRegistry:
    def __init__(self, memory: MemoryManager = None):
        self.memory = memory or MemoryManager()
        self._tools: Dict[str, Callable] = {}
        self._schemas: List[Dict[str, Any]] = []
        self._tool_action_types: Dict[str, str] = {}
        self._register_default_tools()

    def register(
        self,
        name: str,
        description: str,
        parameters: Dict[str, Any],
        func: Callable,
        action_type: str = ""
    ):
        self._tools[name] = func
        if action_type:
            self._tool_action_types[name] = action_type
        self._schemas.append({
            "name": name,
            "description": description,
            "parameters": parameters
        })

    def _register_default_tools(self):
        # 1. System Telemetry
        self.register(
            name="get_system_telemetry",
            description="Returns current PC health: CPU utilization %, RAM usage, GPU temperature/VRAM, disk storage (D: and C:), and battery level.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=lambda: SystemTools.get_telemetry()
        )

        # 2. System Health & Diagnostics
        def _check_health():
            from agents.system_agent.agent import SystemAgent
            return SystemAgent().check_health()

        self.register(
            name="check_system_health",
            description="Evaluates CPU, RAM, GPU temperature, and Drive C/D storage against safety thresholds and returns active alerts.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=_check_health
        )

        # 3. Open Application
        self.register(
            name="open_application",
            description="Launches an installed software application on Windows (e.g., chrome, vscode, notepad, spotify, terminal, calculator, explorer).",
            parameters={
                "type": "object",
                "properties": {
                    "app_name": {"type": "string", "description": "The name of the application to open."}
                },
                "required": ["app_name"]
            },
            func=lambda app_name: SystemTools.open_application(app_name)
        )

        # 4. Close Application (CRITICAL - guarded)
        def _close_app(app_name: str):
            from integrations.windows.system_controller import WindowsSystemController
            return WindowsSystemController.close_application(app_name)

        self.register(
            name="close_application",
            description="Closes or terminates a running Windows application by name. Requires user confirmation.",
            parameters={
                "type": "object",
                "properties": {
                    "app_name": {"type": "string", "description": "The name of the application to close."}
                },
                "required": ["app_name"]
            },
            func=_close_app,
            action_type="CLOSE_APP"
        )

        # 5. Lock Workstation (CRITICAL - guarded)
        self.register(
            name="lock_workstation",
            description="Locks the user's Windows computer instantly for security. Requires user confirmation.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=lambda: SystemTools.lock_workstation(),
            action_type="LOCK_WORKSTATION"
        )

        # 6. Take Screenshot
        self.register(
            name="take_screenshot",
            description="Takes a high-resolution screenshot of the user's primary monitor and saves it to Drive D.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=lambda: SystemTools.take_screenshot()
        )

        # 7. Search Files on Drive D
        def _search_files(query: str):
            from integrations.windows.system_controller import WindowsSystemController
            return WindowsSystemController.search_files_d_drive(query)

        self.register(
            name="search_files",
            description="Searches for files matching a filename query on Drive D.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Filename or keyword to search for on Drive D."}
                },
                "required": ["query"]
            },
            func=_search_files
        )

        # 8. Search Web
        self.register(
            name="search_web",
            description="Searches the live internet for recent news, facts, current events, or documentation.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search keyword or question."}
                },
                "required": ["query"]
            },
            func=lambda query: WebTools.web_search(query)
        )

        # 9. Get Weather
        self.register(
            name="get_weather",
            description="Gets the current weather and temperature for any city.",
            parameters={
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "Name of the city (e.g., Hyderabad, London, Tokyo). Default is 'auto'."}
                },
                "required": []
            },
            func=lambda city="auto": WebTools.get_weather(city)
        )

        # 10. Remember Fact
        self.register(
            name="remember_fact",
            description="Permanently stores a personal fact, habit, project info, or preference about the user into Kally's persistent memory.",
            parameters={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Short identifier (e.g., 'favorite_editor', 'current_project', 'diet')."},
                    "value": {"type": "string", "description": "The fact or preference details to remember."},
                    "category": {"type": "string", "description": "Category (e.g., 'preference', 'project', 'profile')."}
                },
                "required": ["key", "value"]
            },
            func=lambda key, value, category="general": self.memory.remember_fact(key, value, category)
        )

        # 11. Productivity Tasks
        def _add_task(title: str, priority: str = "normal"):
            from agents.productivity_agent.agent import ProductivityAgent
            return ProductivityAgent().add_task(title, priority)

        def _list_tasks(status: str = "pending"):
            from agents.productivity_agent.agent import ProductivityAgent
            return ProductivityAgent().list_tasks(status)

        def _complete_task(task_id: int):
            from agents.productivity_agent.agent import ProductivityAgent
            return ProductivityAgent().complete_task(int(task_id))

        def _daily_briefing():
            from agents.productivity_agent.agent import ProductivityAgent
            return ProductivityAgent().generate_daily_briefing()

        self.register(
            name="add_task",
            description="Adds a new task to the user's persistent task queue on Drive D.",
            parameters={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Title of the task."},
                    "priority": {"type": "string", "enum": ["low", "normal", "high", "urgent"], "description": "Task priority."}
                },
                "required": ["title"]
            },
            func=_add_task
        )

        self.register(
            name="list_tasks",
            description="Lists tasks from the user's persistent task queue.",
            parameters={
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["pending", "completed", "all"], "description": "Filter by task status."}
                },
                "required": []
            },
            func=_list_tasks
        )

        self.register(
            name="complete_task",
            description="Marks a specific task ID as completed.",
            parameters={
                "type": "object",
                "properties": {
                    "task_id": {"type": "integer", "description": "Numeric ID of the task to complete."}
                },
                "required": ["task_id"]
            },
            func=_complete_task
        )

        self.register(
            name="daily_briefing",
            description="Generates an executive daily briefing with current time, hardware telemetry, and pending tasks.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=_daily_briefing
        )

        # 12. Document RAG Query
        def _query_docs(question: str):
            from agents.document_agent.agent import DocumentAgent
            return DocumentAgent().execute_directive("QUERY_DOCS", {"question": question})

        self.register(
            name="query_documents",
            description="Searches indexed PDF, Word, and Excel documents on Drive D and returns matching excerpts with citations.",
            parameters={
                "type": "object",
                "properties": {
                    "question": {"type": "string", "description": "Question or topic to search inside indexed documents."}
                },
                "required": ["question"]
            },
            func=_query_docs
        )

        # 13. Scheduler
        def _schedule_reminder(message: str, minutes: float = 5.0):
            from services.scheduler.scheduler import scheduler
            job_id = scheduler.schedule_in_minutes(message, minutes=float(minutes))
            return {"status": "scheduled", "job_id": job_id, "message": message, "minutes": minutes}

        def _list_jobs():
            from services.scheduler.scheduler import scheduler
            return scheduler.list_jobs(only_active=True)

        self.register(
            name="schedule_reminder",
            description="Schedules a reminder notification to fire after a given number of minutes.",
            parameters={
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "Reminder message."},
                    "minutes": {"type": "number", "description": "Delay in minutes before firing."}
                },
                "required": ["message", "minutes"]
            },
            func=_schedule_reminder
        )

        self.register(
            name="list_scheduled_jobs",
            description="Lists all active scheduled jobs and reminders.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=_list_jobs
        )

    def get_schemas(self) -> List[Dict[str, Any]]:
        return self._schemas

    def get_openai_tools(self) -> List[Dict[str, Any]]:
        """Formats registered tool schemas for Ollama / OpenAI / Bedrock tool-calling APIs."""
        return [
            {
                "type": "function",
                "function": {
                    "name": schema["name"],
                    "description": schema["description"],
                    "parameters": schema["parameters"]
                }
            }
            for schema in self._schemas
        ]

    def execute(self, name: str, args: Dict[str, Any], user_confirmed: bool = False) -> Any:
        """Executes a registered tool, enforcing ApprovalGate for critical actions."""
        if name not in self._tools:
            return {"error": f"Tool '{name}' not found."}

        action_type = self._tool_action_types.get(name)
        if action_type:
            risk = SecurityPolicy.evaluate_action_risk(action_type, str(args))
            if risk in (RiskLevel.HIGH, RiskLevel.CRITICAL):
                target = args.get("app_name", name) if isinstance(args, dict) else name
                guarded = ApprovalGate.execute_guarded(
                    action_type=action_type,
                    target=str(target),
                    execution_func=lambda: self._tools[name](**(args or {})),
                    user_confirmed=user_confirmed,
                    actor="LLMToolCaller"
                )
                return guarded

        try:
            return self._tools[name](**(args or {}))
        except Exception as e:
            return {"error": f"Error executing tool '{name}': {str(e)}"}
