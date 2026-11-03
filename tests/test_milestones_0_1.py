"""
Unit and integration tests for Milestone 0 and Milestone 1 of Kally.
"""

import sys
from pathlib import Path

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from security.policy import SecurityPolicy, RiskLevel
from security.approvals import ApprovalGate
from security.audit import AuditLogger
from core.model_router import ModelRouter, LanguageType
from core.task_planner import TaskPlanner
from core.orchestrator import KallyOrchestrator
from core.event_bus import bus


def test_milestone_0_security():
    print("[TEST M0] Security & Audit Policy...")
    # 1. Action risk classification
    assert SecurityPolicy.evaluate_action_risk("DELETE_FILE") == RiskLevel.CRITICAL
    assert SecurityPolicy.evaluate_action_risk("LOCK_WORKSTATION") == RiskLevel.CRITICAL
    assert SecurityPolicy.evaluate_action_risk("GET_TELEMETRY") == RiskLevel.LOW

    # 2. Guarded execution without confirmation should block
    res_blocked = ApprovalGate.execute_guarded(
        action_type="DELETE_FILE",
        target="D:/important.txt",
        execution_func=lambda: "DELETED",
        user_confirmed=False
    )
    assert res_blocked.get("blocked") is True
    print(" -> Critical action correctly blocked pending approval.")

    # 3. Guarded execution with confirmation should succeed
    res_allowed = ApprovalGate.execute_guarded(
        action_type="DELETE_FILE",
        target="D:/important.txt",
        execution_func=lambda: "DELETED_SUCCESS",
        user_confirmed=True
    )
    assert res_allowed.get("blocked") is False
    assert res_allowed.get("result") == "DELETED_SUCCESS"
    print(" -> Critical action executed after confirmation.")

    # 4. Check audit log
    audit = AuditLogger()
    recent = audit.get_recent_logs(5)
    assert len(recent) > 0
    print(" -> Audit events recorded successfully.")


def test_milestone_1_router_and_orchestrator():
    print("\n[TEST M1] Bilingual Routing & Orchestration...")
    router = ModelRouter()

    # 1. Language detection
    assert router.detect_language("Check CPU usage and memory stats") == LanguageType.ENGLISH
    print(" -> English query detected.")

    assert router.detect_language("సిస్టమ్ ఎలా ఉంది?") == LanguageType.TELUGU
    print(" -> Telugu Unicode query detected.")

    assert router.detect_language("eeroju weather ela undi?") == LanguageType.TANGLISH
    print(" -> Tanglish (phonetic Telugu) query detected.")

    # 2. Task planner
    tasks = TaskPlanner.plan("Check system stats and then take a screenshot")
    assert len(tasks) == 2
    assert tasks[0].intent == "GET_TELEMETRY"
    assert tasks[1].intent == "TAKE_SCREENSHOT"
    print(" -> Multi-step planner decomposed compound directive.")

    # 3. Orchestrator Fast Intent
    orch = KallyOrchestrator()
    res = orch.process("system status")
    assert "CPU" in res["response"] and "RAM" in res["response"]
    print(" -> Fast deterministic intent executed instantly.")

    # 4. Telugu query handling
    te_res = orch.process("సిస్టమ్ ఎలా ఉంది?")
    assert te_res["language"] == "te"
    print(" -> Telugu orchestration pipeline active.")

    print("\n[+] Milestone 0 and Milestone 1 test suite PASSED successfully!")


if __name__ == "__main__":
    test_milestone_0_security()
    test_milestone_1_router_and_orchestrator()
