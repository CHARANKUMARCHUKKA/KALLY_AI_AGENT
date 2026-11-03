"""
Approval Workflow System for Kally.
Intercepts critical and destructive system operations, requiring user confirmation.
"""

from typing import Callable, Any, Optional
from pydantic import BaseModel
from .policy import SecurityPolicy, RiskLevel
from .audit import AuditLogger

audit = AuditLogger()


class ApprovalRequest(BaseModel):
    action_type: str
    target: str
    risk_level: RiskLevel
    description: str
    is_approved: bool = False


class ApprovalGate:
    @classmethod
    def evaluate(cls, action_type: str, target: str, description: str = "") -> ApprovalRequest:
        risk = SecurityPolicy.evaluate_action_risk(action_type, target)
        return ApprovalRequest(
            action_type=action_type,
            target=target,
            risk_level=risk,
            description=description or f"Request to execute '{action_type}' on '{target}'.",
            is_approved=(risk == RiskLevel.LOW)
        )

    @classmethod
    def execute_guarded(
        cls,
        action_type: str,
        target: str,
        execution_func: Callable[[], Any],
        user_confirmed: bool = False,
        actor: str = "agent"
    ) -> Any:
        req = cls.evaluate(action_type, target)

        if req.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL) and not user_confirmed:
            audit.log("APPROVAL_BLOCKED", actor, action_type, target, "PENDING_CONFIRMATION")
            return {
                "blocked": True,
                "reason": (
                    f"⚠️ [SECURITY INTERCEPT] Action '{action_type}' on '{target}' "
                    f"requires your explicit confirmation, Sir. Please confirm to proceed."
                ),
                "approval_request": req.model_dump()
            }

        try:
            result = execution_func()
            audit.log("ACTION_EXECUTED", actor, action_type, target, "SUCCESS", {"result": str(result)[:200]})
            return {"blocked": False, "result": result}
        except Exception as e:
            audit.log("ACTION_FAILED", actor, action_type, target, "ERROR", {"error": str(e)})
            raise e
