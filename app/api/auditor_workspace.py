"""Period-scoped auditor review workspace."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from psycopg.rows import dict_row

from app.api.auth import check_origin
from app.core.authorization import require_roles, require_period
from app.core.database import connect
from app.core.security import audit
from app.services.audit.signatures import get_signed_package
from app.services.intelligence.assurance_workflow import (
    load_trusted_public_key,
)
from app.services.audit.review import (
    inspect_package,
    authorize_decision,
    validate_decision,
)


router = APIRouter(
    prefix="/api/auditor",
    tags=["Auditor workspace"],
)


class Decision(BaseModel):
    decision: Literal[
        "REVIEWED",
        "CORRECTIONS_REQUIRED",
        "INSUFFICIENT_EVIDENCE",
    ]
    rationale: str = Field(min_length=20, max_length=4000)
    evidence_sha256: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )


def trusted_key():
    try:
        return load_trusted_public_key()
    except (ValueError, OSError):
        raise HTTPException(
            503, "Trusted audit identity unavailable"
        )


def signed_package(period_id, snapshot_id):
    package = get_signed_package(period_id, snapshot_id)

    if package is None:
        raise HTTPException(404, "Signed evidence not found")

    return package


@router.get("/periods")
def periods(user=Depends(require_roles("auditor"))):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT p.id, p.company_id,
                       p.start_date, p.end_date, p.status
                FROM reporting_periods p
                JOIN period_access a ON a.period_id = p.id
                WHERE a.user_id = %s
                ORDER BY p.start_date DESC
                LIMIT 100
            """, (user["id"],))
            return cur.fetchall()


@router.get("/periods/{period_id}/packages")
def packages(
    period_id: str,
    user=Depends(require_roles("auditor")),
):
    require_period(period_id, user)

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT e.id, e.period_id,
                       e.content_sha256, e.created_at,
                       s.key_id, s.signed_at
                FROM evidence_snapshots e
                JOIN evidence_signatures s
                  ON s.snapshot_id = e.id
                WHERE e.period_id = %s
                ORDER BY e.created_at DESC
                LIMIT 100
            """, (period_id,))
            return cur.fetchall()


@router.get("/periods/{period_id}/packages/{snapshot_id}")
def inspect(
    period_id: str,
    snapshot_id: str,
    user=Depends(require_roles("auditor")),
):
    require_period(period_id, user)

    package = signed_package(period_id, snapshot_id)
    result = inspect_package(package, trusted_key())

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT id, reviewer_id, evidence_sha256,
                       decision, rationale, created_at
                FROM auditor_decisions
                WHERE period_id = %s AND snapshot_id = %s
                ORDER BY id DESC
                LIMIT 100
            """, (period_id, snapshot_id))

            result["review_history"] = cur.fetchall()

            audit(
                cur, user["id"],
                "auditor_package_inspected",
                snapshot_id,
                "success",
            )

    return result


@router.post(
    "/periods/{period_id}/packages/{snapshot_id}/decisions",
    status_code=201,
)
def decide(
    period_id: str,
    snapshot_id: str,
    body: Decision,
    request: Request,
    user=Depends(require_roles("auditor")),
):
    check_origin(request)
    require_period(period_id, user)

    package = signed_package(period_id, snapshot_id)

    try:
        rationale = validate_decision(
            body.decision,
            body.rationale,
            body.evidence_sha256,
        )

        authorize_decision(
            package,
            trusted_key(),
            user,
            body.evidence_sha256,
        )

    except PermissionError as exc:
        raise HTTPException(403, str(exc))

    except ValueError as exc:
        raise HTTPException(409, str(exc))

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            # Recheck the assignment inside the write transaction.
            cur.execute("""
                SELECT period_id FROM period_access
                WHERE user_id = %s AND period_id = %s
                FOR SHARE
            """, (user["id"], period_id))

            if cur.fetchone() is None:
                raise HTTPException(403, "Access denied")

            cur.execute("""
                SELECT content_sha256
                FROM evidence_snapshots
                WHERE id = %s AND period_id = %s
                FOR SHARE
            """, (snapshot_id, period_id))

            row = cur.fetchone()

            if not row or row["content_sha256"] != body.evidence_sha256:
                raise HTTPException(409, "Evidence changed")

            cur.execute("""
                INSERT INTO auditor_decisions (
                    snapshot_id, period_id, reviewer_id,
                    evidence_sha256, decision, rationale
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING *
            """, (
                snapshot_id,
                period_id,
                user["id"],
                body.evidence_sha256,
                body.decision,
                rationale,
            ))

            result = cur.fetchone()

            audit(
                cur, user["id"],
                "auditor_decision_recorded",
                snapshot_id,
                "success",
            )

    return {
        "review": result,
        "independent_assurance": "NOT_GRANTED",
        "legal_compliance": "NOT_DETERMINED",
    }
