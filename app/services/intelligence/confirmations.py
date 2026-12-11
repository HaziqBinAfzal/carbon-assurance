"""Evidence-bound, single-use verification confirmations."""

import hashlib
import re
import secrets
from uuid import uuid4

from psycopg.rows import dict_row

from app.core.database import connect
from app.core.security import audit

from app.services.intelligence.login_binding import (
    require_login_session,
)

from app.services.intelligence.planner import Intent

from app.services.intelligence.execution_policy import (
    Decision,
    evaluate_plan,
)

from app.services.intelligence.evidence_ingestion import (
    MAX_BYTES,
)

from app.services.intelligence.workflow_registry import (
    WorkflowUnavailable,
    resolve_workflow,
    validate_workflow,
)

from app.services.intelligence.repository import (
    require_owner,
    validate_text,
    execute_verification_in_transaction,
)


TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{43}$")


ALLOWED_ROLES = frozenset({
    "sustainability",
    "verifier",
})


class ConfirmationRejected(Exception):
    """Confirmation cannot be issued or consumed."""


def fingerprint(raw):
    return hashlib.sha256(raw).hexdigest()


def require_active_identity(cur, owner_id):
    cur.execute("""
        SELECT id, role, active
        FROM users
        WHERE id = %s
        FOR SHARE
    """, (owner_id,))

    user = cur.fetchone()

    if (
        not user
        or user["active"] is not True
        or user["role"] not in ALLOWED_ROLES
    ):
        raise ConfirmationRejected(
            "identity_not_authorized"
        )

    return user


def validate_evidence(instruction, filename, raw):
    instruction = validate_text(instruction, 4000)
    filename = validate_text(filename, 255)

    if (
        "/" in filename
        or "\\" in filename
        or not filename.lower().endswith(".csv")
    ):
        raise ValueError("Invalid CSV filename")

    if (
        not isinstance(raw, bytes)
        or not 1 <= len(raw) <= MAX_BYTES
    ):
        raise ValueError("Invalid evidence size or type")

    return instruction, filename


def issue_confirmation(
    owner_id,
    session_id,
    intent,
    instruction,
    filename,
    raw,
    *,
    login_hash,
):
    instruction, filename = validate_evidence(
        instruction, filename, raw
    )

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            user = require_active_identity(
                cur, owner_id
            )

            require_login_session(
                cur, owner_id, login_hash
            )

            require_owner(
                cur, owner_id, session_id
            )

            policy = evaluate_plan(
                intent,
                role=user["role"],
                session_owned=True,
                evidence_present=True,
                media_type="text/csv",
            )

            if (
                policy.decision
                is not Decision.CONFIRMATION_REQUIRED
            ):
                raise ConfirmationRejected(
                    policy.reason
                )

            # Validate the evidence before requesting
            # approval. No result is persisted here.
            workflow = resolve_workflow(intent)
            validate_workflow(intent, raw)

            token = secrets.token_urlsafe(32)
            confirmation_id = uuid4()
            digest = fingerprint(raw)

            cur.execute("""
                WITH timestamp_value AS (
                    SELECT clock_timestamp() AS ts
                )
                INSERT INTO intelligence_confirmations (
                    id,
                    token_sha256,
                    login_session_sha256,
                    owner_id,
                    session_id,
                    intent,
                    workflow,
                    instruction,
                    filename,
                    evidence_sha256,
                    evidence_size,
                    media_type,
                    created_at,
                    expires_at
                )
                SELECT
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, 'text/csv',
                    ts,
                    ts + INTERVAL '120 seconds'
                FROM timestamp_value
                RETURNING expires_at
            """, (
                confirmation_id,
                fingerprint(token.encode("ascii")),
                login_hash,
                owner_id,
                session_id,
                intent.value,
                workflow.workflow_id,
                instruction,
                filename,
                digest,
                len(raw),
            ))

            expires_at = cur.fetchone()["expires_at"]

            audit(
                cur,
                owner_id,
                "intelligence_confirmation_issued",
                str(confirmation_id),
                "pending",
            )

            return {
                "confirmation_id": str(confirmation_id),
                "confirmation_token": token,
                "status": "confirmation_required",
                "workflow": workflow.workflow_id,
                "instruction": instruction,
                "filename": filename,
                "evidence_sha256": digest,
                "evidence_size": len(raw),
                "expires_at": expires_at.isoformat(),
                "execution_authorized": False,
            }


def consume_confirmation(
    owner_id,
    session_id,
    token,
    instruction,
    filename,
    raw,
    *,
    login_hash,
):
    if (
        not isinstance(token, str)
        or not TOKEN_PATTERN.fullmatch(token)
    ):
        raise ConfirmationRejected(
            "invalid_confirmation"
        )

    instruction, filename = validate_evidence(
        instruction, filename, raw
    )

    token_hash = fingerprint(
        token.encode("ascii")
    )

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            user = require_active_identity(
                cur, owner_id
            )

            require_login_session(
                cur, owner_id, login_hash
            )

            require_owner(
                cur, owner_id, session_id
            )

            cur.execute("""
                SELECT *
                FROM intelligence_confirmations
                WHERE token_sha256 = %s
                  AND owner_id = %s
                  AND session_id = %s
                FOR UPDATE
            """, (
                token_hash,
                owner_id,
                session_id,
            ))

            record = cur.fetchone()

            if not record:
                raise ConfirmationRejected(
                    "invalid_confirmation"
                )

            if record["login_session_sha256"] != login_hash:
                raise ConfirmationRejected(
                    "login_session_binding_mismatch"
                )

            if record["consumed_at"] is not None:
                raise ConfirmationRejected(
                    "confirmation_already_consumed"
                )

            cur.execute("""
                SELECT clock_timestamp() AS ts
            """)

            approved_at = cur.fetchone()["ts"]

            require_login_session(
                cur, owner_id, login_hash
            )

            if approved_at >= record["expires_at"]:
                raise ConfirmationRejected(
                    "confirmation_expired"
                )

            try:
                intent = Intent(record["intent"])
                workflow = resolve_workflow(intent)
            except (ValueError, WorkflowUnavailable):
                raise ConfirmationRejected(
                    "confirmation_workflow_unavailable"
                ) from None

            if (
                record["instruction"] != instruction
                or record["filename"] != filename
                or record["evidence_size"] != len(raw)
                or record["evidence_sha256"]
                    != fingerprint(raw)
                or record["media_type"] != "text/csv"
                or record["workflow"] != workflow.workflow_id
                or record["media_type"] != workflow.media_type
            ):
                raise ConfirmationRejected(
                    "confirmation_binding_mismatch"
                )

            policy = evaluate_plan(
                intent,
                role=user["role"],
                session_owned=True,
                evidence_present=True,
                media_type="text/csv",
            )

            if (
                policy.decision
                is not Decision.CONFIRMATION_REQUIRED
            ):
                raise ConfirmationRejected(
                    policy.reason
                )

            result = execute_verification_in_transaction(
                cur,
                owner_id,
                session_id,
                instruction,
                filename,
                raw,
                intent=intent,
            )

            run_id = result["run_id"]

            cur.execute("""
                UPDATE intelligence_confirmations
                SET consumed_at = %s,
                    run_id = %s
                WHERE id = %s
                  AND consumed_at IS NULL
            """, (
                approved_at,
                run_id,
                record["id"],
            ))

            if cur.rowcount != 1:
                raise ConfirmationRejected(
                    "confirmation_consumption_failed"
                )

            audit(
                cur,
                owner_id,
                "intelligence_confirmation_consumed",
                str(record["id"]),
                "completed",
            )

            return result
