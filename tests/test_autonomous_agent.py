"""
Test suite for Fully Automated AI Agent & Autonomous Daemon.
Verifies ReAct (Thought-Action-Observation-Reflection) goal execution,
tactical decomposition, mission persistence on Drive D, and daemon sentinels.
"""

import sys
import time
from pathlib import Path

# Force UTF-8 encoding
sys.stdout.reconfigure(encoding="utf-8")

# Setup project root
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from kally.config import Config
from core.event_bus import bus
from core.autonomous_engine import AutonomousGoalEngine, AutonomousDaemon
from core.orchestrator import KallyOrchestrator


def test_autonomous_goal_engine():
    print("[*] Testing Autonomous ReAct Goal Engine on Drive D...")
    engine = AutonomousGoalEngine()
    assert str(engine.db_path).startswith("D:"), f"Missions DB not on Drive D: {engine.db_path}"

    # 1. Test Tactical Decomposition
    goal = "Check hardware health, list pending tasks, and show memory"
    steps = engine.decompose_goal_to_tactical_steps(goal)
    assert len(steps) >= 2
    print(f"  [+] Decomposed goal into {len(steps)} tactical steps: {steps}")

    # 2. Execute Autonomous Mission
    mission = engine.execute_goal(goal, max_steps=4)
    assert mission["status"] == "COMPLETED"
    assert mission["total_steps"] >= 2
    assert len(mission["trace"]) >= 2

    # Check ReAct trace integrity
    step1 = mission["trace"][0]
    assert "thought" in step1
    assert "action" in step1
    assert "observation" in step1
    assert "reflection" in step1
    print(f"  [+] Step 1 Thought: {step1['thought']}")
    print(f"  [+] Step 1 Action:  {step1['action']}")
    print(f"  [+] Step 1 Obs:     {step1['observation'][:60]}...")
    print(f"  [+] Step 1 Refl:    {step1['reflection']}")

    # 3. Verify SQLite Persistence on Drive D
    history = engine.list_missions(limit=3)
    assert len(history) > 0
    assert history[0]["status"] == "COMPLETED"
    print(f"  [+] Mission #{history[0]['id']} verified in SQLite: '{history[0]['goal']}' ({history[0]['total_steps']} steps).")
    print("  [✓] Autonomous Goal Engine tests PASSED.\n")


def test_autonomous_daemon():
    print("[*] Testing Autonomous Daemon & Background Sentinels...")
    daemon = AutonomousDaemon(interval_sec=1.0)

    # 1. Run a single proactive observation tick
    cycle_res = daemon.tick_once()
    assert cycle_res["status"] == "cycle_complete"
    print(f"  [+] Daemon observation cycle complete. Proactive actions: {cycle_res['actions'] or ['Nominal surveillance']}")

    # 2. Test Daemon thread lifecycle
    daemon.start()
    assert daemon._running is True
    time.sleep(1.5)
    daemon.stop()
    assert daemon._running is False
    print("  [+] Autonomous Daemon thread started and stopped cleanly.")
    print("  [✓] Autonomous Daemon tests PASSED.\n")


def test_orchestrator_autonomous_directive():
    print("[*] Testing Orchestrator Autonomous Directive Routing...")
    orch = KallyOrchestrator()

    try:
        # 1. Trigger Autonomous Mission via natural language command
        res = orch.process("autonomous goal: Check system health and list tasks")
        assert res["engine"] == "AUTONOMOUS_GOAL_ENGINE"
        assert "Autonomous Mission Completed" in res["response"]
        print(f"  [+] Autonomous Mission response verified:\n{res['response'][:140]}...\n")

        # 2. List Autonomous Missions
        res_list = orch.process("list missions")
        assert "Autonomous mission history on Drive D" in res_list["response"]
        print(f"  [+] Mission history listing verified.")
    finally:
        orch.shutdown()

    print("  [✓] Orchestrator Autonomous integration tests PASSED.\n")


if __name__ == "__main__":
    print("=====================================================================")
    print("   KALLY FULLY AUTOMATED AI AGENT & AUTONOMOUS ENGINE VERIFICATION  ")
    print("=====================================================================")
    test_autonomous_goal_engine()
    test_autonomous_daemon()
    test_orchestrator_autonomous_directive()
    print("=====================================================================")
    print("   ALL AUTONOMOUS AI AGENT VERIFICATION TESTS COMPLETED (PASS)       ")
    print("=====================================================================")
