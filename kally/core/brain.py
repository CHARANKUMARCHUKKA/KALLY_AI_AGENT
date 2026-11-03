"""
Hybrid Brain for Kally.
Intelligently routes between Cloud (Google Gemini / OpenAI) and Local (Ollama)
with a deterministic offline fallback for instant system commands.
"""

import json
import httpx
from typing import Dict, Any, List, Optional
from ..config import Config
from .persona import get_system_prompt
from .memory import MemoryManager
from ..tools.registry import ToolRegistry


class HybridBrain:
    def __init__(self, memory: MemoryManager = None, tool_registry: ToolRegistry = None):
        self.memory = memory or MemoryManager()
        self.tools = tool_registry or ToolRegistry(self.memory)
        self.gemini_client = None

        if Config.GEMINI_API_KEY:
            try:
                from google import genai
                self.gemini_client = genai.Client(api_key=Config.GEMINI_API_KEY)
            except Exception as e:
                print(f"[Brain Warning] Failed to initialize Google GenAI: {e}")

    def process_user_input(self, user_text: str) -> Dict[str, Any]:
        """
        Main intelligence pipeline:
        1. Checks offline deterministic actions (ultra-fast zero-latency response for common PC commands).
        2. Tries Cloud LLM (Gemini) if configured for complex reasoning and tool calling.
        3. Tries Local Ollama if available.
        4. Gracefully informs user if no model is connected.
        """
        user_text = user_text.strip()
        if not user_text:
            return {"response": "I am standing by, Sir.", "tool_executed": None}

        # Save user message to memory
        self.memory.save_message(role="user", content=user_text)

        # 1. Check Fast Deterministic Intent (0ms latency, 100% offline)
        fast_action = self._check_fast_intent(user_text)
        if fast_action:
            self.memory.save_message(role="assistant", content=fast_action["response"])
            return fast_action

        # 2. Try Cloud LLM (Gemini)
        if self.gemini_client and Config.AI_MODE in ("hybrid", "cloud"):
            try:
                cloud_res = self._run_gemini(user_text)
                if cloud_res:
                    self.memory.save_message(role="assistant", content=cloud_res["response"])
                    return cloud_res
            except Exception as e:
                print(f"[Cloud Brain Fallback] Gemini error: {e}")

        # 3. Try Local Ollama
        if Config.AI_MODE in ("hybrid", "local"):
            local_res = self._run_ollama(user_text)
            if local_res:
                self.memory.save_message(role="assistant", content=local_res["response"])
                return local_res

        # 4. Fallback when neither cloud key nor local model is running
        fallback_msg = (
            f"All operational systems are active, {Config.USER_NAME}. "
            f"To enable advanced conversational reasoning and live tool orchestration, "
            f"please provide your GEMINI_API_KEY in the .env file or start Ollama locally."
        )
        self.memory.save_message(role="assistant", content=fallback_msg)
        return {"response": fallback_msg, "tool_executed": None}

    def _check_fast_intent(self, text: str) -> Optional[Dict[str, Any]]:
        """Handles immediate PC automation commands instantly without LLM latency."""
        t = text.lower()

        # Telemetry / Status
        if any(w in t for w in ["system status", "system stats", "cpu usage", "pc health", "telemetry", "how are you running"]):
            data = self.tools.execute("get_system_telemetry", {})
            msg = (
                f"All systems nominal, {Config.USER_NAME}. CPU is at {data['cpu_percent']}%, "
                f"RAM usage is {data['ram_percent']}% ({data['ram_used_gb']} GB used), "
                f"and you have {data['disk_free_gb']} GB free on drive C."
            )
            return {"response": msg, "tool_executed": "get_system_telemetry", "data": data}

        # Workstation Lock
        if any(w in t for w in ["lock pc", "lock computer", "lock screen", "lock workstation"]):
            res = self.tools.execute("lock_workstation", {})
            return {"response": f"Locking workstation immediately, {Config.USER_NAME}.", "tool_executed": "lock_workstation"}

        # Screenshot
        if any(w in t for w in ["take screenshot", "capture screen", "screenshot"]):
            res = self.tools.execute("take_screenshot", {})
            return {"response": f"Screen capture recorded successfully, {Config.USER_NAME}.", "tool_executed": "take_screenshot"}

        # App Launcher
        if t.startswith("open ") or t.startswith("launch "):
            app = t.replace("open ", "").replace("launch ", "").strip()
            res = self.tools.execute("open_application", {"app_name": app})
            return {"response": f"Opening {app} now, {Config.USER_NAME}.", "tool_executed": "open_application"}

        # Time
        if any(w in t for w in ["what time is it", "current time", "what's the time"]):
            from ..tools.web_tools import WebTools
            curr_time = WebTools.get_current_time()
            return {"response": f"It is currently {curr_time}, {Config.USER_NAME}.", "tool_executed": "get_current_time"}

        # Memory / facts listing
        if any(w in t for w in ["what do you remember", "list facts", "show memory"]):
            facts = self.memory.list_all_facts()
            if not facts:
                return {"response": f"My memory bank is currently clear, {Config.USER_NAME}.", "tool_executed": "list_facts"}
            msg = f"Here is what I have committed to memory, {Config.USER_NAME}:\n" + "\n".join(facts)
            return {"response": msg, "tool_executed": "list_facts"}

        return None

    def _run_gemini(self, user_text: str) -> Optional[Dict[str, Any]]:
        """Executes prompt via Google Gemini with Function Calling."""
        user_facts = self.memory.list_all_facts()
        system_prompt = get_system_prompt(user_facts)

        history = self.memory.get_recent_history(limit=6)
        contents = []
        for h in history[:-1]:
            contents.append({
                "role": "user" if h["role"] == "user" else "model",
                "parts": [{"text": h["content"]}]
            })
        contents.append({"role": "user", "parts": [{"text": user_text}]})

        response = self.gemini_client.models.generate_content(
            model=Config.GEMINI_MODEL,
            contents=contents,
            config={
                "system_instruction": system_prompt,
                "temperature": 0.5,
            }
        )

        reply_text = response.text or ""
        return {"response": reply_text, "tool_executed": None}

    def _run_ollama(self, user_text: str) -> Optional[Dict[str, Any]]:
        """Executes prompt against local Ollama instance."""
        try:
            user_facts = self.memory.list_all_facts()
            system_prompt = get_system_prompt(user_facts)
            with httpx.Client(timeout=15.0) as client:
                res = client.post(
                    f"{Config.OLLAMA_BASE_URL}/api/chat",
                    json={
                        "model": Config.OLLAMA_MODEL,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_text}
                        ],
                        "stream": False
                    }
                )
                if res.status_code == 200:
                    ans = res.json().get("message", {}).get("content", "")
                    return {"response": ans, "tool_executed": None}
        except Exception:
            pass
        return None
