"""
Unified Production Pytest Suite for Kally AI Operating System.
Runs fast, deterministic tests across all core subsystems without requiring
live internet, microphone hardware, or external LLM servers.
"""

import asyncio
import json
import sys
from pathlib import Path
import httpx
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from kally.config import Config
from kally.tools.registry import ToolRegistry
from core.react_agent import ReActAgentLoop
from core.orchestrator import KallyOrchestrator
from services.database.document_rag import DocumentRAGEngine
from agents.productivity_agent.agent import ProductivityAgent
from agents.coding_agent.agent import CodingAgent
from agents.system_agent.agent import SystemAgent
from kally.ui.tray import create_kally_icon, KallyTrayApp
import kally.ui.server as hud_server


@pytest.fixture
def orchestrator():
    orch = KallyOrchestrator()
    yield orch
    orch.shutdown()


def test_drive_d_quarantine_invariants():
    assert str(Config.BASE_DIR).startswith("D:")
    assert str(Config.DATA_DIR).startswith("D:")
    assert str(Config.DB_PATH).startswith("D:")
    assert str(Config.MISSIONS_DB_PATH).startswith("D:")


def test_security_and_interactive_confirmation_flow(orchestrator):
    # 1. Blocked action creates pending confirmation
    res_blocked = orchestrator.process("close dummy_app_not_running")
    assert res_blocked.get("blocked") is True
    assert res_blocked.get("requires_confirmation") is True
    assert orchestrator.pending_confirmation is not None

    # 2. Cancel clears pending state
    res_cancel = orchestrator.process("cancel")
    assert res_cancel.get("cancelled") is True
    assert orchestrator.pending_confirmation is None

    # 3. Confirm resumes original command
    orchestrator.process("close dummy_app_not_running")
    res_confirm = orchestrator.process("confirm")
    assert res_confirm.get("blocked") is not True
    assert orchestrator.pending_confirmation is None


def test_dynamic_react_tool_calling_and_approval_gate():
    class ScriptedLLM:
        def __init__(self, turns):
            self.turns = list(turns)

        def chat_with_tools(self, messages, tools):
            return self.turns.pop(0) if self.turns else {"content": "Done", "tool_calls": []}

    registry = ToolRegistry()

    # Multi-step tool chaining
    llm_chain = ScriptedLLM([
        {"content": "Checking telemetry.", "tool_calls": [{"name": "get_system_telemetry", "arguments": {}}]},
        {"content": "Telemetry verified.", "tool_calls": []}
    ])
    res = ReActAgentLoop(llm_chain, registry).run("How is my PC?")
    assert res["status"] == "COMPLETED"
    assert res["tools_used"] == ["get_system_telemetry"]

    # ApprovalGate interception on LLM-requested critical tool
    llm_danger = ScriptedLLM([
        {"content": "Locking.", "tool_calls": [{"name": "lock_workstation", "arguments": {}}]}
    ])
    res_block = ReActAgentLoop(llm_danger, registry).run("Lock PC", user_confirmed=False)
    assert res_block["status"] == "PENDING_APPROVAL"
    assert res_block["blocked"] is True


def test_hybrid_vector_rag(tmp_path):
    db_file = tmp_path / "rag_test.db"
    doc_file = tmp_path / "specs.txt"
    doc_file.write_text("Workstation GPU is NVIDIA RTX 3050 with 6GB VRAM.", encoding="utf-8")

    rag = DocumentRAGEngine(db_path=db_file)
    idx = rag.index_document(str(doc_file))
    assert idx["status"] == "success"

    # Semantic match with zero exact keyword overlap ("graphics card" -> "NVIDIA RTX 3050")
    hits = rag.query("Which graphics card is installed?")
    assert len(hits) > 0
    assert "RTX 3050" in hits[0]["excerpt"]
    assert hits[0]["semantic_score"] > 0.2


def test_coding_agent_sandbox_and_safety(tmp_path):
    agent = CodingAgent(sandbox_dir=tmp_path)
    bad = agent.execute_directive("WRITE_SCRIPT", {"filename": "bad.py", "code": "import os; os.system('format c:')"})
    assert bad["status"] == "blocked"

    good = agent.execute_directive("WRITE_SCRIPT", {"filename": "ok.py", "code": "print('hello_kally')"})
    assert good["status"] == "success"

    exec_res = agent.execute_directive("EXECUTE_SCRIPT", {"filename": "ok.py"}, user_confirmed=True)
    assert exec_res["status"] == "success"
    assert "hello_kally" in exec_res["stdout"]


def test_productivity_and_system_agents(tmp_path):
    prod = ProductivityAgent(db_path=tmp_path / "tasks.db")
    added = prod.add_task("Verify tray launcher", priority="high")
    assert added["status"] == "success"
    assert len(prod.list_tasks("pending")) == 1

    sys_agent = SystemAgent()
    health = sys_agent.check_health()
    assert health["status"] in ("healthy", "warning", "critical")


def test_tray_app_and_icon_generation():
    img = create_kally_icon(64)
    assert img.size == (64, 64)
    tray = KallyTrayApp(port=8765)
    menu = tray.build_menu()
    assert menu is not None


def test_fastapi_hud_endpoints():
    try:
        html_text = (hud_server.STATIC_DIR / "index.html").read_text(encoding="utf-8")
        assert "PROJECT // KALLY" in html_text
        assert 'id="approvalBanner"' in html_text

        tel = hud_server.SystemTools.get_telemetry()
        assert "cpu_percent" in tel
        assert "disk_free_gb" in tel

        route_paths = {getattr(r, "path", None) for r in hud_server.app.routes}
        assert "/" in route_paths
        assert "/api/telemetry" in route_paths
        assert "/ws" in route_paths
    finally:
        hud_server.orchestrator.shutdown()
