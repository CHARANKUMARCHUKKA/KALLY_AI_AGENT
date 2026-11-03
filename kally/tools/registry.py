"""
Tool registry and execution engine for Kally.
Exposes tools to LLM function calling and executes tool calls.
"""

import json
from typing import Dict, Any, List, Callable
from .system_tools import SystemTools
from .web_tools import WebTools
from ..core.memory import MemoryManager


class ToolRegistry:
    def __init__(self, memory: MemoryManager = None):
        self.memory = memory or MemoryManager()
        self._tools: Dict[str, Callable] = {}
        self._schemas: List[Dict[str, Any]] = []
        self._register_default_tools()

    def register(self, name: str, description: str, parameters: Dict[str, Any], func: Callable):
        self._tools[name] = func
        self._schemas.append({
            "name": name,
            "description": description,
            "parameters": parameters
        })

    def _register_default_tools(self):
        # 1. System Telemetry
        self.register(
            name="get_system_telemetry",
            description="Returns current PC health: CPU utilization %, RAM usage, disk storage, and battery level.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=lambda: SystemTools.get_telemetry()
        )

        # 2. Open Application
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

        # 3. Lock Workstation
        self.register(
            name="lock_workstation",
            description="Locks the user's Windows computer instantly for security.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=lambda: SystemTools.lock_workstation()
        )

        # 4. Take Screenshot
        self.register(
            name="take_screenshot",
            description="Takes a high-resolution screenshot of the user's primary monitor and saves it.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=lambda: SystemTools.take_screenshot()
        )

        # 5. Search Web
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

        # 6. Get Weather
        self.register(
            name="get_weather",
            description="Gets the current weather and temperature for any city.",
            parameters={
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "Name of the city (e.g., London, Tokyo, New York). Default is 'auto'."}
                },
                "required": []
            },
            func=lambda city="auto": WebTools.get_weather(city)
        )

        # 7. Remember Fact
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

        # 8. Add Note
        self.register(
            name="add_note",
            description="Creates a new persistent note or to-do task for the user.",
            parameters={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Title of the note or task."},
                    "content": {"type": "string", "description": "Detailed body content of the note."}
                },
                "required": ["title", "content"]
            },
            func=lambda title, content: f"Note #{self.memory.add_note(title, content)} saved."
        )

        # 9. List Notes
        self.register(
            name="list_notes",
            description="Lists all saved notes and to-do items.",
            parameters={"type": "object", "properties": {}, "required": []},
            func=lambda: self.memory.list_notes()
        )

    def get_schemas(self) -> List[Dict[str, Any]]:
        return self._schemas

    def execute(self, name: str, args: Dict[str, Any]) -> Any:
        if name not in self._tools:
            return f"Error: Tool '{name}' not found."
        try:
            return self._tools[name](**args)
        except Exception as e:
            return f"Error executing tool '{name}': {str(e)}"

