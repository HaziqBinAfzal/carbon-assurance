"""Deterministic policy for advisory intelligence plans.

This module evaluates workflow eligibility only.
It does not authenticate users or execute operations.
"""

from dataclasses import dataclass
from enum import Enum

from app.services.intelligence.planner import Intent


class Decision(str, Enum):
    DENIED = "denied"
    CLARIFICATION = "clarification_required"
    UNAVAILABLE = "workflow_unavailable"
    EVIDENCE_REQUIRED = "evidence_required"
    CONFIRMATION_REQUIRED = "confirmation_required"


@dataclass(frozen=True)
class PolicyResult:
    decision: Decision
    reason: str
    workflow: str | None = None


ALLOWED_ROLES = frozenset({
    "sustainability",
    "verifier",
})

# Only the existing electricity verification adapter
# is eligible for conversational integration.
IMPLEMENTED_WORKFLOWS = frozenset({
    Intent.SCOPE2,
})


def evaluate_plan(
    intent,
    *,
    role,
    session_owned,
    evidence_present,
    media_type=None,
):
    """Evaluate eligibility without granting execution authority."""

    if not isinstance(role, str) or role not in ALLOWED_ROLES:
        return PolicyResult(
            Decision.DENIED,
            "role_not_authorized",
        )

    if session_owned is not True:
        return PolicyResult(
            Decision.DENIED,
            "session_access_denied",
        )

    if not isinstance(intent, Intent):
        return PolicyResult(
            Decision.DENIED,
            "invalid_intent",
        )

    if intent is Intent.UNSUPPORTED:
        return PolicyResult(
            Decision.DENIED,
            "unsupported_operation",
        )

    if intent is Intent.CLARIFY:
        return PolicyResult(
            Decision.CLARIFICATION,
            "instruction_requires_clarification",
        )

    if intent not in IMPLEMENTED_WORKFLOWS:
        return PolicyResult(
            Decision.UNAVAILABLE,
            "adapter_not_integrated",
        )

    if evidence_present is not True:
        return PolicyResult(
            Decision.EVIDENCE_REQUIRED,
            "supporting_evidence_required",
        )

    if media_type != "text/csv":
        return PolicyResult(
            Decision.DENIED,
            "unsupported_evidence_type",
        )

    return PolicyResult(
        Decision.CONFIRMATION_REQUIRED,
        "explicit_workflow_confirmation_required",
        workflow=intent.value,
    )
