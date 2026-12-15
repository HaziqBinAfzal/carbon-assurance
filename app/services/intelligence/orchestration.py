"""Authenticated orchestration of advisory intelligence plans."""

from psycopg.rows import dict_row
from app.services.intelligence.workflow_registry import WORKFLOWS

from app.core.database import connect

from app.services.intelligence.planner import (
    Intent,
    classify_instruction,
)

from app.services.intelligence.execution_policy import (
    Decision,
    evaluate_plan,
)

from app.services.intelligence.confirmations import (
    require_active_identity,
    issue_confirmation,
)

from app.services.intelligence.login_binding import (
    require_login_session,
)

from app.services.intelligence.repository import (
    require_owner,
    validate_text,
)


def authorize_context(owner_id, session_id, login_hash):
    """Validate access without holding locks during AI inference."""

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            user = require_active_identity(cur, owner_id)

            require_login_session(
                cur, owner_id, login_hash
            )

            require_owner(
                cur, owner_id, session_id
            )

            return user["role"]


def prepare_verification(
    owner_id,
    session_id,
    login_hash,
    instruction,
    filename,
    raw,
    workflow_id=None,
):
    instruction = validate_text(instruction, 4000)

    authorize_context(
        owner_id, session_id, login_hash
    )

    # The model receives the instruction only.
    # It receives no login token or evidence contents.
    if workflow_id is None:
        plan = classify_instruction(instruction)
    else:
        workflow = next(
            (w for w in WORKFLOWS.values()
             if w.workflow_id == workflow_id),
            None,
        )
        if workflow is None:
            raise ValueError("Unknown verification workflow")

        plan = {
            "intent": workflow.intent.value,
            "model": "deterministic",
            "duration_ms": 0,
            "reason": "Explicit workflow selection",
        }

    intent = Intent(plan["intent"])

    # Revalidate after inference in case the user
    # logged out or lost access during planning.
    role = authorize_context(
        owner_id, session_id, login_hash
    )

    policy = evaluate_plan(
        intent,
        role=role,
        session_owned=True,
        evidence_present=bool(raw),
        media_type="text/csv" if raw else None,
    )

    result = {
        "session_id": str(session_id),
        "plan": plan,
        "decision": policy.decision.value,
        "reason": policy.reason,
        "execution_authorized": False,
    }

    if policy.decision is Decision.CONFIRMATION_REQUIRED:
        result["confirmation"] = issue_confirmation(
            owner_id,
            session_id,
            intent,
            instruction,
            filename,
            raw,
            login_hash=login_hash,
        )

    return result
