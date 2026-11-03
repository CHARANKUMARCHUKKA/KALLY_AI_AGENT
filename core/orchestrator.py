"""
Master Orchestrator for Kally.
Directs input parsing, model routing, security gating, and agent execution.
"""

from typing import Dict, Any, Optional
from kally.config import Config
from kally.core.memory import MemoryManager
from kally.tools.registry import ToolRegistry
from .model_router import ModelRouter, LanguageType
from .task_planner import TaskPlanner
from .event_bus import bus
from security.approvals import ApprovalGate


class KallyOrchestrator:
    def __init__(self, memory: MemoryManager = None):
        self.memory = memory or MemoryManager()
        self.tools = ToolRegistry(self.memory)
        self.router = ModelRouter()
        self.planner = TaskPlanner()

    def process(self, user_text: str, user_confirmed_action: bool = False) -> Dict[str, Any]:
        """Processes user directive with security gating and model routing."""
        user_text = user_text.strip()
        if not user_text:
            return {"response": f"Standing by, {Config.USER_NAME}.", "tool": None}

        # Save to memory & publish event
        self.memory.save_message(role="user", content=user_text)
        bus.publish("user_message", {"text": user_text})

        # 1. Check Fast Deterministic Intent (0ms latency, zero token cost)
        fast_result = self._handle_fast_intent(user_text, user_confirmed_action)
        if fast_result:
            self.memory.save_message(role="assistant", content=fast_result["response"])
            bus.publish("assistant_response", fast_result)
            return fast_result

        # 2. Query Model Router for best execution engine
        route_decision = self.router.select_engine(user_text)
        engine = route_decision["engine"]
        lang = route_decision["language"]

        system_prompt = self._build_system_prompt(lang)

        # 3. Route to selected engine
        response_text = ""
        if engine == "CLOUD":
            history = self.memory.get_recent_history(limit=6)
            response_text = self.router.cloud.generate(user_text, system_prompt, history=history)

        elif engine == "LOCAL":
            response_text = self.router.ollama.generate(user_text, system_prompt)

        # 4. Fallback if response failed or engine is OFFLINE_FALLBACK
        if not response_text:
            if lang in (LanguageType.TELUGU, LanguageType.TANGLISH):
                response_text = f"క్షమించండి {Config.USER_NAME}, ప్రస్తుతం క్లౌడ్ లేదా లోకల్ మోడల్ అందుబాటులో లేదు. కానీ సిస్టమ్ కమాండ్స్ అన్నీ పనిచేస్తున్నాయి."
            else:
                response_text = (
                    f"All operational systems are functional, {Config.USER_NAME}. "
                    f"To enable advanced bilingual and conversational reasoning, "
                    f"please verify your GEMINI_API_KEY in .env or run Ollama locally."
                )

        self.memory.save_message(role="assistant", content=response_text)
        result = {"response": response_text, "engine": engine, "language": lang.value, "tool": None}
        bus.publish("assistant_response", result)
        return result

    def _handle_fast_intent(self, text: str, user_confirmed: bool) -> Optional[Dict[str, Any]]:
        t = text.lower()

        # Telemetry / Health
        if any(w in t for w in ["system status", "telemetry", "pc health", "hardware stats", "cpu usage"]):
            data = self.tools.execute("get_system_telemetry", {})
            c_note = f" (Note: Drive C has {data['disk_c_free_gb']} GB left; all Kally models are locked to Drive D)." if data.get("c_drive_warning") else ""
            msg = (
                f"All systems nominal, {Config.USER_NAME}. CPU load is {data['cpu_percent']}%, "
                f"RAM usage is {data['ram_percent']}% ({data['ram_used_gb']} GB used), "
                f"and {data['disk_free_gb']} GB are available on primary Drive D{c_note}"
            )
            return {"response": msg, "tool": "get_system_telemetry", "data": data}

        # Screenshot
        if any(w in t for w in ["take screenshot", "capture screen", "screenshot"]):
            res = self.tools.execute("take_screenshot", {})
            return {"response": f"Screen capture recorded successfully, {Config.USER_NAME}.", "tool": "take_screenshot"}

        # Lock Station (Guarded action)
        if any(w in t for w in ["lock pc", "lock computer", "lock screen", "lock workstation"]):
            guard_res = ApprovalGate.execute_guarded(
                action_type="LOCK_WORKSTATION",
                target="host_workstation",
                execution_func=lambda: self.tools.execute("lock_workstation", {}),
                user_confirmed=user_confirmed,
                actor="Kally"
            )
            if guard_res.get("blocked"):
                return {"response": guard_res["reason"], "tool": "lock_workstation", "blocked": True}
            return {"response": f"Workstation locked securely, {Config.USER_NAME}.", "tool": "lock_workstation"}

        # App Launcher
        if t.startswith("open ") or t.startswith("launch "):
            app = t.replace("open ", "").replace("launch ", "").strip()
            res = self.tools.execute("open_application", {"app_name": app})
            return {"response": f"Initiating launch for {app}, {Config.USER_NAME}.", "tool": "open_application"}

        # Time
        if any(w in t for w in ["what time is it", "current time", "what's the time"]):
            from kally.tools.web_tools import WebTools
            curr_time = WebTools.get_current_time()
            return {"response": f"It is currently {curr_time}, {Config.USER_NAME}.", "tool": "get_current_time"}

        # Memory listing
        if any(w in t for w in ["what do you remember", "list facts", "show memory"]):
            facts = self.memory.list_all_facts()
            if not facts:
                return {"response": f"Memory bank is currently clear, {Config.USER_NAME}.", "tool": "list_facts"}
            msg = f"Here is what I have committed to memory, {Config.USER_NAME}:\n" + "\n".join(facts)
            return {"response": msg, "tool": "list_facts"}

        return None

    def _build_system_prompt(self, lang: LanguageType) -> str:
        facts = self.memory.list_all_facts()
        facts_block = "\n### USER PROFILE & MEMORIES\n" + "\n".join(f"- {f}" for f in facts) if facts else ""

        bilingual_instruction = ""
        if lang == LanguageType.TELUGU:
            bilingual_instruction = (
                "The user is speaking in Telugu. Respond in polite, natural Telugu. "
                "Keep sentences clear and concise."
            )
        elif lang == LanguageType.TANGLISH:
            bilingual_instruction = (
                "The user is speaking Tanglish (Telugu written in English script or mixed Telugu-English). "
                "Understand their intent clearly. Respond in natural, friendly English mixed with appropriate Telugu phrases, or polite Telugu."
            )

        return f"""You are Kally, an advanced, autonomous personal AI assistant and personal operating system built into {Config.USER_NAME}'s workstation.

### CHARACTER & DEMEANOR
- Tone: Sophisticated, polite, witty, calm, and hyper-competent.
- Addressing: Address the user as "{Config.USER_NAME}".
- Brevity: Deliver punchy, efficient answers (1-3 sentences) suitable for both voice and visual display.
{bilingual_instruction}
{facts_block}
"""
