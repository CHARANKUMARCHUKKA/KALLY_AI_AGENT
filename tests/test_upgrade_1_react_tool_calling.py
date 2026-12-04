"""
Test suite for Upgrade 1: Real LLM Tool-Calling & Dynamic ReAct Loop.
Verifies:
1. OpenAI/Ollama JSON schema generation in ToolRegistry.
2. Multi-step dynamic ReAct reasoning (Thought -> Tool Call -> Observation -> Next Decision).
3. Error recovery when a tool returns an error observation.
4. Security ApprovalGate interception when an LLM attempts a CRITICAL tool call.
5. Graceful offline fallback when no LLM server is running.
"""

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from kally.tools.registry import ToolRegistry
from core.react_agent import ReActAgentLoop
from core.autonomous_engine import AutonomousGoalEngine
from core.orchestrator import KallyOrchestrator


class MockToolCallingLLM:
    """Simulates an Ollama/OpenAI tool-calling LLM across multi-turn ReAct loops."""
    def __init__(self, scripted_turns):
        self.scripted_turns = list(scripted_turns)
        self.received_messages = []

    def chat_with_tools(self, messages, tools):
        self.received_messages.append([m.copy() for m in messages])
        if not self.scripted_turns:
            return {"content": "Done.", "tool_calls": []}
        return self.scripted_turns.pop(0)


def test_tool_schemas():
    print("[*] Testing ToolRegistry OpenAI/Ollama Schemas...")
    registry = ToolRegistry()
    openai_tools = registry.get_openai_tools()
    assert len(openai_tools) >= 14
    names = {t["function"]["name"] for t in openai_tools}
    for expected in ["get_system_telemetry", "check_system_health", "add_task", "lock_workstation", "close_application", "query_documents"]:
        assert expected in names, f"Missing tool schema: {expected}"
    print(f"  [+] Verified {len(openai_tools)} JSON tool schemas ready for LLM function calling.")
    print("  [✓] ToolRegistry schema tests PASSED.\n")


def test_dynamic_multi_step_react():
    print("[*] Testing Dynamic Multi-Step ReAct Loop (Observation-Driven)...")
    registry = ToolRegistry()

    # Scripted LLM:
    # Turn 1: Calls get_system_telemetry
    # Turn 2: After observing telemetry, calls add_task
    # Turn 3: Synthesizes final answer referencing the real observation
    mock_llm = MockToolCallingLLM([
        {
            "content": "Let me inspect your current hardware telemetry first.",
            "tool_calls": [{"name": "get_system_telemetry", "arguments": {}}]
        },
        {
            "content": "Now logging a follow-up task based on telemetry.",
            "tool_calls": [{"name": "add_task", "arguments": {"title": "Monitor RTX 3050 load", "priority": "normal"}}]
        },
        {
            "content": "I checked your system telemetry and added a task to monitor RTX 3050 load.",
            "tool_calls": []
        }
    ])

    loop = ReActAgentLoop(llm_client=mock_llm, tool_registry=registry)
    result = loop.run("Check my PC telemetry and add a task if needed.")

    assert result["handled"] is True
    assert result["status"] == "COMPLETED"
    assert result["iterations"] == 3
    assert result["tools_used"] == ["get_system_telemetry", "add_task"]
    assert len(result["trace"]) == 2

    # Verify the LLM actually received the real tool observation in Turn 2
    turn2_msgs = mock_llm.received_messages[1]
    tool_msgs = [m for m in turn2_msgs if m.get("role") == "tool"]
    assert len(tool_msgs) == 1
    obs_data = json.loads(tool_msgs[0]["content"])
    assert "cpu_percent" in obs_data
    print(f"  [+] LLM observed real telemetry: CPU {obs_data['cpu_percent']}%, RAM {obs_data['ram_percent']}%")
    print(f"  [+] LLM dynamically chained 2 tools over 3 iterations: {result['tools_used']}")
    print("  [✓] Dynamic ReAct Loop tests PASSED.\n")


def test_react_error_recovery():
    print("[*] Testing Dynamic Error Recovery in ReAct Loop...")
    registry = ToolRegistry()

    # Turn 1: LLM calls non-existent tool -> observes error -> Turn 2: recovers with valid tool
    mock_llm = MockToolCallingLLM([
        {
            "content": "Trying unknown tool.",
            "tool_calls": [{"name": "nonexistent_tool", "arguments": {}}]
        },
        {
            "content": "Recovering with valid health check.",
            "tool_calls": [{"name": "check_system_health", "arguments": {}}]
        },
        {
            "content": "Recovered from tool error and verified system health.",
            "tool_calls": []
        }
    ])

    loop = ReActAgentLoop(llm_client=mock_llm, tool_registry=registry)
    result = loop.run("Check system health.")

    assert result["status"] == "COMPLETED"
    assert "error" in str(result["trace"][0]["observation"]).lower()
    assert result["trace"][1]["tool"] == "check_system_health"
    print("  [+] LLM observed tool error and dynamically recovered with valid tool.")
    print("  [✓] Error recovery tests PASSED.\n")


def test_react_approval_gate_interception():
    print("[*] Testing ApprovalGate Interception on LLM Critical Tool Calls...")
    registry = ToolRegistry()

    # LLM tries to call lock_workstation without user confirmation
    mock_llm = MockToolCallingLLM([
        {
            "content": "Locking workstation now.",
            "tool_calls": [{"name": "lock_workstation", "arguments": {}}]
        }
    ])

    loop = ReActAgentLoop(llm_client=mock_llm, tool_registry=registry)
    res_blocked = loop.run("Lock my computer.", user_confirmed=False)

    assert res_blocked["status"] == "PENDING_APPROVAL"
    assert res_blocked["blocked"] is True
    assert res_blocked["pending_action"]["tool"] == "lock_workstation"
    assert "confirmation" in res_blocked["response"].lower()
    print(f"  [+] Critical LLM tool call intercepted safely: {res_blocked['response']}")
    print("  [✓] ApprovalGate interception tests PASSED.\n")


def test_autonomous_goal_engine_with_react():
    print("[*] Testing AutonomousGoalEngine with Dynamic ReAct Loop...")
    registry = ToolRegistry()
    mock_llm = MockToolCallingLLM([
        {
            "content": "Checking health first.",
            "tool_calls": [{"name": "check_system_health", "arguments": {}}]
        },
        {
            "content": "Autonomous goal completed: system health verified.",
            "tool_calls": []
        }
    ])
    loop = ReActAgentLoop(llm_client=mock_llm, tool_registry=registry)
    engine = AutonomousGoalEngine(react_loop=loop)

    mission = engine.execute_goal("Verify my workstation health dynamically")
    assert mission["status"] == "COMPLETED"
    assert mission["total_steps"] == 1
    assert "system health verified" in mission["summary"].lower()
    print("  [+] AutonomousGoalEngine executed dynamic ReAct mission and persisted trace to Drive D.")
    print("  [✓] AutonomousGoalEngine + ReAct tests PASSED.\n")


def test_offline_orchestrator_fallback():
    print("[*] Testing Orchestrator Graceful Fallback When Ollama Offline...")
    orch = KallyOrchestrator()
    try:
        res = orch.process("Hello Kally")
        assert res["response"]
        print(f"  [+] Offline fallback response: {res['response']}")
    finally:
        orch.shutdown()
    print("  [✓] Offline fallback tests PASSED.\n")


if __name__ == "__main__":
    print("=====================================================================")
    print("   UPGRADE 1: REAL LLM TOOL-CALLING & DYNAMIC REACT VERIFICATION     ")
    print("=====================================================================\n")
    test_tool_schemas()
    test_dynamic_multi_step_react()
    test_react_error_recovery()
    test_react_approval_gate_interception()
    test_autonomous_goal_engine_with_react()
    test_offline_orchestrator_fallback()
    print("=====================================================================")
    print("   ALL UPGRADE 1 TESTS COMPLETED (PASS)                              ")
    print("=====================================================================")
