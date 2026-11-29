"""
Test suite for Milestone 5: Multi-Agent Intelligence Team & Supervisor Coordination.
Verifies ResearchAgent, CodingAgent, ProductivityAgent, SystemAgent,
SupervisorAgent, and Orchestrator integration strictly on Drive D.
"""

import sys
import os
from pathlib import Path

# Force UTF-8 encoding
sys.stdout.reconfigure(encoding="utf-8")

# Setup project root
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from kally.config import Config
from core.orchestrator import KallyOrchestrator
from core.event_bus import bus
from agents.research_agent.agent import ResearchAgent
from agents.coding_agent.agent import CodingAgent
from agents.productivity_agent.agent import ProductivityAgent
from agents.system_agent.agent import SystemAgent
from agents.supervisor import SupervisorAgent


def test_research_agent():
    print("[*] Testing ResearchAgent...")
    agent = ResearchAgent()

    # 1. Weather check
    w_res = agent.execute_directive("GET_WEATHER", {"city": "Hyderabad"})
    assert w_res["status"] == "success"
    print(f"  [+] Weather report generated: {w_res['report'][:50]}...")

    # 2. Topic research
    r_res = agent.execute_directive("RESEARCH_TOPIC", {"topic": "Python asyncio"})
    assert r_res["status"] == "success"
    assert "synthesis" in r_res
    print(f"  [+] Research synthesis generated: {r_res['synthesis'][:60]}...")
    print("  [✓] ResearchAgent tests PASSED.\n")


def test_coding_agent():
    print("[*] Testing CodingAgent & Quarantined Sandbox on Drive D...")
    agent = CodingAgent()
    assert str(agent.sandbox_dir).startswith("D:"), f"Sandbox not on Drive D: {agent.sandbox_dir}"

    # 1. AST Syntax analysis
    valid_code = "def calculate_orbit(r):\n    return 3.14159 * (r ** 2)\n"
    res_valid = agent.execute_directive("ANALYZE_CODE", {"code": valid_code})
    assert res_valid["valid"] is True
    assert "calculate_orbit" in res_valid["functions"]

    invalid_code = "def broken_func(\n"
    res_invalid = agent.execute_directive("ANALYZE_CODE", {"code": invalid_code})
    assert res_invalid["valid"] is False

    # 2. Destructive safety check
    dangerous_code = "import os; os.system('format c: /q')"
    write_danger = agent.execute_directive("WRITE_SCRIPT", {"filename": "danger.py", "code": dangerous_code})
    assert write_danger["status"] == "blocked"
    print("  [+] Destructive format command successfully intercepted and BLOCKED.")

    # 3. Write and execute benign script in sandbox
    safe_script = "print('Kally Sandbox Verification: Operational on Drive D')\n"
    write_res = agent.execute_directive("WRITE_SCRIPT", {"filename": "test_sandbox.py", "code": safe_script})
    assert write_res["status"] == "success"
    assert Path(write_res["path"]).exists()

    # Unconfirmed execution should be blocked by ApprovalGate
    exec_unconfirmed = agent.execute_directive("EXECUTE_SCRIPT", {"filename": "test_sandbox.py"}, user_confirmed=False)
    assert exec_unconfirmed["status"] == "blocked"
    print("  [+] Unconfirmed execution blocked by Security ApprovalGate.")

    # Confirmed execution should succeed
    exec_confirmed = agent.execute_directive("EXECUTE_SCRIPT", {"filename": "test_sandbox.py"}, user_confirmed=True)
    assert exec_confirmed["status"] == "success"
    assert "Operational on Drive D" in exec_confirmed["stdout"]
    print(f"  [+] Sandbox script stdout: {exec_confirmed['stdout']}")
    print("  [✓] CodingAgent tests PASSED.\n")


def test_productivity_agent():
    print("[*] Testing ProductivityAgent & Tasks Database on Drive D...")
    agent = ProductivityAgent()
    assert str(agent.db_path).startswith("D:"), f"Tasks DB not on Drive D: {agent.db_path}"

    # 1. Add tasks
    t1 = agent.execute_directive("ADD_TASK", {"title": "Inspect RTX 3050 thermals", "priority": "high"})
    assert t1["status"] == "success"
    task_id = t1["task_id"]

    t2 = agent.execute_directive("ADD_TASK", {"title": "Review Drive D storage headroom", "priority": "normal"})
    assert t2["status"] == "success"

    # 2. List tasks
    list_res = agent.execute_directive("LIST_TASKS", {"status": "pending"})
    assert list_res["status"] == "success"
    assert list_res["count"] >= 2
    print(f"  [+] Listed {list_res['count']} pending tasks.")

    # 3. Complete task
    comp_res = agent.execute_directive("COMPLETE_TASK", {"task_id": task_id})
    assert comp_res["status"] == "success"
    assert comp_res["completed"] is True

    # 4. Daily briefing
    briefing = agent.execute_directive("DAILY_BRIEFING")
    assert briefing["status"] == "success"
    assert "Hardware:" in briefing["briefing_text"]
    print(f"  [+] Daily briefing generated:\n{briefing['briefing_text'][:120]}...\n")
    print("  [✓] ProductivityAgent tests PASSED.\n")


def test_system_agent():
    print("[*] Testing SystemAgent & Event Bus Threshold Monitoring...")
    agent = SystemAgent()

    # 1. Live health check
    health = agent.execute_directive("CHECK_HEALTH")
    assert health["status"] in ("healthy", "warning", "critical")
    print(f"  [+] Live system health status: {health['status'].upper()}")

    # 2. Comprehensive Diagnostics
    diag = agent.execute_directive("GET_DIAGNOSTICS")
    assert diag["status"] == "success"
    assert "DIAGNOSTIC REPORT" in diag["report"]
    print(f"  [+] Diagnostic report sample:\n{diag['report'][:150]}...\n")

    # 3. Threshold event trigger verification
    alerts_captured = []
    bus.subscribe("system_threshold_alert", lambda e: alerts_captured.append(e))

    # Temporarily lower threshold to test event bus alert trigger
    agent.thresholds["cpu_percent"] = 0.1
    agent.check_health()
    agent.thresholds["cpu_percent"] = 90.0  # restore

    assert len(alerts_captured) > 0, "System threshold alert was not published to event bus!"
    print(f"  [+] Event bus alert successfully triggered: {alerts_captured[0]['status']}")
    print("  [✓] SystemAgent tests PASSED.\n")


def test_supervisor_agent():
    print("[*] Testing SupervisorAgent & Multi-Agent Coordination...")
    supervisor = SupervisorAgent()

    # 1. Roster verification
    roster = supervisor.get_agent_roster()
    assert len(roster) == 8
    print(f"  [+] Supervisor manages all 8 specialist agents: {', '.join(roster)}")

    # 2. Query decomposition
    multi_query = "check health and also list tasks"
    subtasks = supervisor.decompose_query(multi_query)
    assert len(subtasks) == 2
    assert subtasks[0] == "check health"
    assert subtasks[1] == "list tasks"

    # 3. Multi-agent composite orchestration
    result = supervisor.orchestrate(multi_query)
    assert result["handled"] is True
    assert "SystemAgent" in result["agents"]
    assert "ProductivityAgent" in result["agents"]
    print(f"  [+] Composite response generated across {len(result['agents'])} agents:\n{result['response'][:180]}...")
    print("  [✓] SupervisorAgent tests PASSED.\n")


def test_orchestrator_integration():
    print("[*] Testing Orchestrator Multi-Agent Delegation...")
    orch = KallyOrchestrator()

    # 1. Single agent task via orchestrator
    res_task = orch.process("add task urgent: Verify GPU NVML cooling")
    assert "Task added to your queue" in res_task["response"]
    assert res_task["engine"] == "SUPERVISOR"
    print(f"  [+] Orchestrator -> Supervisor: {res_task['response']}")

    # 2. Briefing directive via orchestrator
    res_briefing = orch.process("daily briefing")
    assert res_briefing["engine"] == "SUPERVISOR"
    assert "Good day, Sir" in res_briefing["response"]
    print(f"  [+] Orchestrator -> Daily Briefing: {res_briefing['response'][:100]}...")

    # 3. Diagnostics directive via orchestrator
    res_diag = orch.process("diagnostics")
    assert res_diag["engine"] == "SUPERVISOR"
    assert "DIAGNOSTIC REPORT" in res_diag["response"]
    print(f"  [+] Orchestrator -> System Diagnostics: Verified.")
    print("  [✓] Orchestrator Multi-Agent tests PASSED.\n")


if __name__ == "__main__":
    print("=====================================================================")
    print("   KALLY MILESTONE 5: MULTI-AGENT INTELLIGENCE TEAM VERIFICATION     ")
    print("=====================================================================\n")
    test_research_agent()
    test_coding_agent()
    test_productivity_agent()
    test_system_agent()
    test_supervisor_agent()
    test_orchestrator_integration()
    print("=====================================================================")
    print("   ALL MILESTONE 5 MULTI-AGENT VERIFICATION TESTS COMPLETED (PASS)   ")
    print("=====================================================================")
