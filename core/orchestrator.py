"""
Master Orchestrator for Kally.
Directs input parsing, model routing, security gating, and agent execution.
"""

from typing import Dict, Any, Optional
from kally.config import Config
from kally.core.memory import MemoryManager
from kally.tools.registry import ToolRegistry
from agents.pc_agent.agent import PCAgent
from agents.document_agent.agent import DocumentAgent
from agents.memory_agent.agent import MemoryAgent
from agents.research_agent.agent import ResearchAgent
from agents.coding_agent.agent import CodingAgent
from agents.productivity_agent.agent import ProductivityAgent
from agents.system_agent.agent import SystemAgent
from agents.supervisor import SupervisorAgent
from core.autonomous_engine import AutonomousGoalEngine, autonomous_daemon
from core.react_agent import ReActAgentLoop
from services.scheduler.scheduler import scheduler
from services.scheduler.proactive_jobs import proactive_manager
from .model_router import ModelRouter, LanguageType
from .task_planner import TaskPlanner
from .event_bus import bus
from security.approvals import ApprovalGate


class KallyOrchestrator:
    def __init__(self, memory: MemoryManager = None):
        self.memory = memory or MemoryManager()
        self.tools = ToolRegistry(self.memory)
        self.pc_agent = PCAgent()
        self.doc_agent = DocumentAgent()
        self.memory_agent = MemoryAgent(self.memory)
        self.research_agent = ResearchAgent()
        self.coding_agent = CodingAgent()
        self.productivity_agent = ProductivityAgent()
        self.system_agent = SystemAgent()
        self.supervisor = SupervisorAgent(
            memory=self.memory,
            pc_agent=self.pc_agent,
            doc_agent=self.doc_agent,
            memory_agent=self.memory_agent,
            research_agent=self.research_agent,
            coding_agent=self.coding_agent,
            productivity_agent=self.productivity_agent,
            system_agent=self.system_agent
        )
        self.router = ModelRouter()
        self.planner = TaskPlanner()
        self.react_loop = ReActAgentLoop(llm_client=self.router.ollama, tool_registry=self.tools)
        self.scheduler = scheduler
        self.proactive_manager = proactive_manager
        self.proactive_manager.setup_default_proactive_jobs()
        self.scheduler.start()
        self.autonomous_engine = AutonomousGoalEngine(
            supervisor=self.supervisor,
            react_loop=self.react_loop
        )
        self.pending_confirmation: Optional[Dict[str, Any]] = None

    def shutdown(self):
        """Cleanly stops background services, scheduler, and autonomous daemons."""
        self.scheduler.stop()
        autonomous_daemon.stop()

    def resolve_pending_confirmation(self, approved: bool) -> Dict[str, Any]:
        """Executes or cancels a previously blocked high-risk action."""
        if not self.pending_confirmation:
            return {"response": f"There is no pending action awaiting confirmation, {Config.USER_NAME}.", "tool": None}

        pending = self.pending_confirmation
        self.pending_confirmation = None

        if approved:
            bus.publish("approval_resolved", {"approved": True, "original_text": pending["original_text"]})
            return self.process(pending["original_text"], user_confirmed_action=True)

        bus.publish("approval_resolved", {"approved": False, "original_text": pending["original_text"]})
        msg = f"Action cancelled safely, {Config.USER_NAME}."
        self.memory.save_message(role="assistant", content=msg)
        res = {"response": msg, "tool": pending.get("tool"), "cancelled": True}
        bus.publish("assistant_response", res)
        return res

    def _record_pending_if_blocked(self, result: Dict[str, Any], original_text: str) -> Dict[str, Any]:
        """Stores pending confirmation state whenever ApprovalGate blocks an action."""
        if result.get("blocked"):
            self.pending_confirmation = {
                "original_text": original_text,
                "tool": result.get("tool"),
                "reason": result.get("response")
            }
            result["requires_confirmation"] = True
        return result

    def process(self, user_text: str, user_confirmed_action: bool = False) -> Dict[str, Any]:
        """Processes user directive with security gating and model routing."""
        user_text = user_text.strip()
        if not user_text:
            return {"response": f"Standing by, {Config.USER_NAME}.", "tool": None}

        # Check if user is responding to a pending confirmation prompt
        lower_text = user_text.lower().strip()
        if self.pending_confirmation and not user_confirmed_action:
            if lower_text in ("confirm", "yes", "approve", "proceed", "allow", "ok confirm"):
                self.memory.save_message(role="user", content=user_text)
                return self.resolve_pending_confirmation(approved=True)
            if lower_text in ("cancel", "no", "deny", "abort", "reject", "stop"):
                self.memory.save_message(role="user", content=user_text)
                return self.resolve_pending_confirmation(approved=False)

        # Save to memory & publish event
        self.memory.save_message(role="user", content=user_text)
        bus.publish("user_message", {"text": user_text})

        # 0. Check Autonomous Mission Goal
        if (
            lower_text.startswith("autonomous goal:") or
            lower_text.startswith("autonomous:") or
            lower_text.startswith("goal:") or
            lower_text.startswith("auto:")
        ):
            goal = user_text.split(":", 1)[1].strip()
            mission_res = self.autonomous_engine.execute_goal(goal, user_confirmed=user_confirmed_action)
            res = {
                "response": mission_res["summary"],
                "engine": "AUTONOMOUS_GOAL_ENGINE",
                "mission_id": mission_res["mission_id"],
                "total_steps": mission_res["total_steps"],
                "tool": "autonomous_goal"
            }
            self.memory.save_message(role="assistant", content=res["response"])
            bus.publish("assistant_response", res)
            return res

        if any(w in lower_text for w in ["list missions", "mission history", "recent missions", "autonomous missions"]):
            missions = self.autonomous_engine.list_missions()
            if not missions:
                msg = f"No autonomous missions recorded yet on Drive D, {Config.USER_NAME}."
            else:
                lines = [f"- [Mission #{m['id']} | {m['status']}] {m['goal']} ({m['total_steps']} steps)" for m in missions]
                msg = f"Autonomous mission history on Drive D, {Config.USER_NAME}:\n" + "\n".join(lines)
            res = {"response": msg, "tool": "list_missions", "engine": "AUTONOMOUS_GOAL_ENGINE"}
            self.memory.save_message(role="assistant", content=res["response"])
            bus.publish("assistant_response", res)
            return res

        # 1. Check Fast Deterministic Intent (0ms latency, zero token cost)
        fast_result = self._handle_fast_intent(user_text, user_confirmed_action)
        if fast_result:
            fast_result = self._record_pending_if_blocked(fast_result, user_text)
            self.memory.save_message(role="assistant", content=fast_result["response"])
            bus.publish("assistant_response", fast_result)
            return fast_result

        # 2. Check Multi-Agent Supervisor (compound directives & specialist tasks)
        supervisor_result = self.supervisor.orchestrate(user_text, user_confirmed_action)
        if supervisor_result["handled"]:
            final_res = {
                "response": supervisor_result["response"],
                "engine": "SUPERVISOR",
                "agents": supervisor_result["agents"],
                "tool": "multi_agent_supervisor"
            }
            self.memory.save_message(role="assistant", content=final_res["response"])
            bus.publish("assistant_response", final_res)
            return final_res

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
            history = self.memory.get_recent_history(limit=6)
            react_res = self.react_loop.run(
                user_text=user_text,
                system_prompt=system_prompt,
                history=history,
                user_confirmed=user_confirmed_action
            )
            if react_res.get("handled"):
                if react_res.get("blocked"):
                    blocked_res = self._record_pending_if_blocked({
                        "response": react_res.get("response"),
                        "engine": "LOCAL_REACT",
                        "language": lang.value,
                        "blocked": True,
                        "pending_action": react_res.get("pending_action"),
                        "tool": (react_res.get("pending_action") or {}).get("tool")
                    }, user_text)
                    self.memory.save_message(role="assistant", content=blocked_res["response"])
                    bus.publish("assistant_response", blocked_res)
                    return blocked_res

                response_text = react_res.get("response", "")
                if response_text:
                    self.memory.save_message(role="assistant", content=response_text)
                    res = {
                        "response": response_text,
                        "engine": "LOCAL_REACT",
                        "language": lang.value,
                        "tools_used": react_res.get("tools_used", []),
                        "tool": (react_res.get("tools_used") or [None])[-1]
                    }
                    bus.publish("assistant_response", res)
                    return res

            response_text = self.router.ollama.generate(user_text, system_prompt)
            if not response_text:
                response_text = self._generate_offline_dialogue(user_text, lang)

        elif engine == "LOCAL_OFFLINE":
            response_text = self._generate_offline_dialogue(user_text, lang)

        # 4. Fallback if response empty
        if not response_text:
            response_text = self._generate_offline_dialogue(user_text, lang)

        self.memory.save_message(role="assistant", content=response_text)
        result = {"response": response_text, "engine": engine, "language": lang.value, "tool": None}
        bus.publish("assistant_response", result)
        return result

    def _generate_offline_dialogue(self, user_text: str, lang: LanguageType) -> str:
        """Intelligent local conversational engine for 100% offline operation."""
        t = user_text.lower().strip()

        # Remember directive pattern: "remember that X is Y" or "remember X"
        if t.startswith("remember that ") or t.startswith("remember "):
            clean = t.replace("remember that ", "").replace("remember ", "").strip()
            self.memory.remember_fact("user_note", clean, "personal")
            if lang == LanguageType.TELUGU:
                return f"గుర్తుపెట్టుకున్నాను {Config.USER_NAME}. డ్రైవ్ D లో మీ మెమరీ లో సేవ్ చేశాను."
            elif lang == LanguageType.TANGLISH:
                return f"Gurthu pettukunnanu {Config.USER_NAME}. Drive D local memory lo store chesaanu."
            return f"I have committed that to your permanent local memory on Drive D, {Config.USER_NAME}."

        # Greetings
        if any(w in t for w in ["hello", "hi kally", "hey kally", "good morning", "good evening", "namaste", "namaskaram", "నమస్కారం", "నమస్తే"]):
            if lang == LanguageType.TELUGU:
                return f"నమస్కారం {Config.USER_NAME}! సిస్టమ్స్ అన్నీ డ్రైవ్ D లో సిద్ధంగా ఉన్నాయి. నేను మీకు ఎలా సహాయపడాలి?"
            elif lang == LanguageType.TANGLISH:
                return f"Namaskaram {Config.USER_NAME}! All Kally systems are active on Drive D. Eeroju meeku ela help cheyyali?"
            return f"Good day, {Config.USER_NAME}. All local systems are operational on Drive D. How may I be of service?"

        # How are you / Health
        if any(w in t for w in ["how are you", "bavunnara", "ela unnaru", "ela undi", "ఎలా ఉంది", "బాగున్నారా", "how do you feel"]):
            if lang == LanguageType.TELUGU:
                return f"నేను చాలా బాగున్నాను {Config.USER_NAME}! NVIDIA RTX 3050 మరియు డ్రైవ్ D లో సిస్టమ్ అంతా సజావుగా నడుస్తోంది."
            elif lang == LanguageType.TANGLISH:
                return f"Nenu chala bagunnanu {Config.USER_NAME}! RTX 3050 GPU and Drive D lo all systems smooth ga run avthunnaayi."
            return f"Functioning at peak efficiency on your RTX 3050, {Config.USER_NAME}. Telemetry parameters are completely nominal."

        # Identity
        if any(w in t for w in ["who are you", "what is your name", "nuvvu evaru", "నువ్వు ఎవరు", "నీ పేరు ఏమిటి", "tell me about yourself"]):
            if lang == LanguageType.TELUGU:
                return f"నేను మీ పర్సనల్ AI ఆపరేటింగ్ సిస్టమ్ 'కల్లీ'. మీ కంప్యూటర్‌లో 100% లోకల్‌గా డ్రైవ్ D లో నడుస్తున్నాను."
            elif lang == LanguageType.TANGLISH:
                return f"Nenu mee personal AI operating system Kally ni. Mee PC lo 100% local ga Drive D lo run avthunnanu."
            return f"I am Kally, your autonomous personal AI operating system, inspired by JARVIS and running 100% locally on Drive D."

        # Storage / Hardware queries
        if any(w in t for w in ["where are you stored", "which drive", "storage location", "drive d", "drive c"]):
            return f"All my code, memory databases, and neural models are strictly locked to Drive D (with 169 GB free), leaving your C drive safe and untouched, {Config.USER_NAME}."

        # Gratitude
        if any(w in t for w in ["thank you", "thanks", "dhanyavadalu", "chala thanks"]):
            if lang in (LanguageType.TELUGU, LanguageType.TANGLISH):
                return f"ధన్యవాదాలు {Config.USER_NAME}! సంతోషం."
            return f"Always an honor to assist you, {Config.USER_NAME}."

        # General helpful fallback
        if lang == LanguageType.TELUGU:
            return f"ఆదేశించండి {Config.USER_NAME}. సిస్టమ్ స్టేటస్, స్క్రీన్‌షాట్, యాప్స్ ఓపెన్ చేయడం లేదా మెమరీ చెక్ చేయడం వంటి పనులు నేను వెంటనే చేయగలను."
        elif lang == LanguageType.TANGLISH:
            return f"Aadesham ivvandi {Config.USER_NAME}. System stats, screenshot capture, apps launching, or memory bank commands nenu ventane execute chestanu."
        return f"Standing by on Drive D, {Config.USER_NAME}. You can instruct me to check hardware status, launch applications, capture screenshots, manage memory, or lock your workstation."

    def _handle_fast_intent(self, text: str, user_confirmed: bool) -> Optional[Dict[str, Any]]:
        t = text.lower()

        # 1. Telemetry / Health & GPU NVML
        if any(w in t for w in ["system status", "telemetry", "pc health", "hardware stats", "cpu usage", "gpu status", "gpu temp"]):
            res = self.pc_agent.execute_directive("GET_TELEMETRY")
            data = res.get("data", {})
            gpu = data.get("gpu", {})
            gpu_str = f", GPU is at {gpu.get('temperature_c', 44)}°C ({gpu.get('vram_used_mb', 0)} MB VRAM used)" if gpu else ""
            c_note = f" (Note: Drive C has {data.get('system_disk_c_free_gb')} GB left; models quarantined on D:)." if data.get("c_drive_low") else ""
            msg = (
                f"All systems nominal, {Config.USER_NAME}. CPU load is {data.get('cpu_percent')}%, "
                f"RAM usage is {data.get('ram_percent')}% ({data.get('ram_used_gb')} GB used){gpu_str}, "
                f"and {data.get('primary_disk_d_free_gb')} GB are free on primary Drive D{c_note}"
            )
            return {"response": msg, "tool": "get_system_telemetry", "data": data}

        # 2. Screenshot
        if any(w in t for w in ["take screenshot", "capture screen", "screenshot"]):
            res = self.pc_agent.execute_directive("TAKE_SCREENSHOT")
            return {"response": f"{res.get('result')}, {Config.USER_NAME}.", "tool": "take_screenshot"}

        # 3. Lock Workstation (Guarded action)
        if any(w in t for w in ["lock pc", "lock computer", "lock screen", "lock workstation"]):
            res = self.pc_agent.execute_directive("LOCK_WORKSTATION", user_confirmed=user_confirmed)
            if res.get("status") == "blocked":
                return {"response": res.get("reason"), "tool": "lock_workstation", "blocked": True}
            return {"response": f"Workstation locked securely, {Config.USER_NAME}.", "tool": "lock_workstation"}

        # 4. Close Application (Guarded action)
        if t.startswith("close ") or t.startswith("terminate ") or t.startswith("kill "):
            app = t.replace("close ", "").replace("terminate ", "").replace("kill ", "").strip()
            res = self.pc_agent.execute_directive("CLOSE_APP", {"app_name": app}, user_confirmed=user_confirmed)
            if res.get("status") == "blocked":
                return {"response": res.get("reason"), "tool": "close_app", "blocked": True}
            return {"response": f"{res.get('result', 'Application closed.')}, {Config.USER_NAME}.", "tool": "close_app"}

        # 5. List Running Applications
        if any(w in t for w in ["running apps", "list apps", "list processes", "running processes"]):
            res = self.pc_agent.execute_directive("LIST_APPS")
            procs = res.get("processes", [])
            lines = [f"- {p['name']} (PID: {p['pid']}, RAM: {p['memory_pct']}%)" for p in procs[:8]]
            msg = f"Currently active primary processes, {Config.USER_NAME}:\n" + "\n".join(lines)
            return {"response": msg, "tool": "list_running_apps", "data": procs}

        # 6. Organize Downloads (Guarded action)
        if any(w in t for w in ["organize downloads", "clean downloads", "sort downloads"]):
            res = self.pc_agent.execute_directive("ORGANIZE_DOWNLOADS", user_confirmed=user_confirmed)
            if res.get("status") == "blocked":
                return {"response": res.get("reason"), "tool": "organize_downloads", "blocked": True}
            counts = res.get("result", {})
            summary = ", ".join(f"{cat}: {cnt}" for cat, cnt in counts.items() if cnt > 0)
            return {"response": f"Downloads organized successfully, {Config.USER_NAME}. Sorted: {summary or 'No new files'}.", "tool": "organize_downloads"}

        # 7. Search Files on Drive D:
        if t.startswith("search files ") or t.startswith("find file ") or t.startswith("find files "):
            q = t.replace("search files ", "").replace("find file ", "").replace("find files ", "").strip()
            res = self.pc_agent.execute_directive("SEARCH_FILES", {"query": q})
            matches = res.get("matches", [])
            lines = [f"- {m}" for m in matches[:6]]
            return {"response": f"Search results for '{q}' on Drive D, {Config.USER_NAME}:\n" + "\n".join(lines), "tool": "search_files"}

        # 8. App Launcher
        if t.startswith("open ") or t.startswith("launch "):
            app = t.replace("open ", "").replace("launch ", "").strip()
            res = self.pc_agent.execute_directive("LAUNCH_APP", {"app_name": app})
            return {"response": f"{res.get('result', f'Initiating launch for {app}')}, {Config.USER_NAME}.", "tool": "open_application"}

        # 9. Time
        if any(w in t for w in ["what time is it", "current time", "what's the time"]):
            from kally.tools.web_tools import WebTools
            curr_time = WebTools.get_current_time()
            return {"response": f"It is currently {curr_time}, {Config.USER_NAME}.", "tool": "get_current_time"}

        # 10. Memory listing & management
        if any(w in t for w in ["what do you remember", "list facts", "show memory"]):
            facts = self.memory.list_all_facts()
            if not facts:
                return {"response": f"Memory bank is currently clear, {Config.USER_NAME}.", "tool": "list_facts"}
            msg = f"Here is what I have committed to memory, {Config.USER_NAME}:\n" + "\n".join(facts)
            return {"response": msg, "tool": "list_facts"}

        if t.startswith("forget ") or t.startswith("delete memory "):
            k = t.replace("forget ", "").replace("delete memory ", "").strip()
            del_res = self.memory_agent.execute_directive("FORGET_FACT", {"key": k})
            return {"response": f"Memory '{k}' has been purged from Drive D storage, {Config.USER_NAME}.", "tool": "forget_fact"}

        if any(w in t for w in ["export memory", "backup memory"]):
            exp_res = self.memory_agent.execute_directive("EXPORT_MEMORY")
            return {"response": f"Memory bank successfully exported to Drive D: {exp_res.get('file_path')}, {Config.USER_NAME}.", "tool": "export_memory"}

        # 11. Document Ingestion & RAG
        if t.startswith("index doc ") or t.startswith("index document "):
            doc_path = t.replace("index doc ", "").replace("index document ", "").strip()
            idx_res = self.doc_agent.execute_directive("INDEX_DOCUMENT", {"file_path": doc_path})
            if idx_res.get("status") == "success":
                return {"response": f"Document '{idx_res.get('file_name')}' indexed successfully on Drive D ({idx_res.get('chunks_indexed')} sections parsed), {Config.USER_NAME}.", "tool": "index_document"}
            return {"response": f"Unable to index document: {idx_res.get('message')}, {Config.USER_NAME}.", "tool": "index_document"}

        if t.startswith("ask doc ") or t.startswith("search docs "):
            q = t.replace("ask doc ", "").replace("search docs ", "").strip()
            rag_res = self.doc_agent.execute_directive("QUERY_DOCS", {"question": q})
            sources = rag_res.get("sources", [])
            if not sources:
                return {"response": f"No indexed documents matched '{q}', {Config.USER_NAME}.", "tool": "query_docs"}
            lines = [f"- [{s['file_name']} - {s['location']}]: {s['excerpt']}" for s in sources]
            msg = f"Document intelligence sources for '{q}', {Config.USER_NAME}:\n" + "\n".join(lines)
            return {"response": msg, "tool": "query_docs", "sources": sources}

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
