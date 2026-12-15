"""Persistent, owner-scoped advisory intelligence."""

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect
from app.core.security import audit

from app.services.intelligence.repository import (
    require_owner,
    SessionNotFound,
)

from app.services.intelligence.orchestration import (
    authorize_context,
)

from app.services.intelligence.unified_analysis import (
    build_intelligence,
    result_digest,
    PIPELINE_VERSION,
)


class AnalysisIntegrityError(RuntimeError):
    pass


def require_completed_run(cur, owner_id, session_id, run_id):
    require_owner(cur, owner_id, session_id)

    cur.execute("""
        SELECT id, workflow, status, result
        FROM intelligence_runs
        WHERE id = %s
          AND session_id = %s
          AND status = 'completed'
    """, (run_id, session_id))

    run = cur.fetchone()

    if run is None:
        raise SessionNotFound("Completed verification not found")

    return run


def read_analysis(cur, run_id, expected_digest):
    cur.execute("""
        SELECT pipeline_version,
               verification_result_sha256,
               analysis,
               created_at
        FROM intelligence_analyses
        WHERE run_id = %s
    """, (run_id,))

    record = cur.fetchone()

    if record is None:
        return None

    if record["verification_result_sha256"] != expected_digest:
        raise AnalysisIntegrityError(
            "Stored analysis does not match verification"
        )

    if record["analysis"].get(
        "verification_result_sha256"
    ) != expected_digest:
        raise AnalysisIntegrityError(
            "Analysis digest mismatch"
        )

    return record


def get_run_analysis(owner_id, session_id, run_id):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            run = require_completed_run(
                cur, owner_id, session_id, run_id
            )

            digest = result_digest(run["result"])

            record = read_analysis(
                cur, run_id, digest
            )

            return {
                "session_id": session_id,
                "run_id": run_id,
                "status": (
                    "available" if record
                    else "not_generated"
                ),
                "intelligence": (
                    record["analysis"] if record
                    else None
                ),
            }


def generate_run_analysis(
    owner_id,
    session_id,
    run_id,
    login_hash,
):
    authorize_context(
        owner_id, session_id, login_hash
    )

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            run = require_completed_run(
                cur, owner_id, session_id, run_id
            )

            result = run["result"]
            digest = result_digest(result)

            existing = read_analysis(
                cur, run_id, digest
            )

    if existing is not None:
        authorize_context(
            owner_id, session_id, login_hash
        )

        return get_run_analysis(
            owner_id, session_id, run_id
        )

    # No database transaction remains open during inference.
    analysis = build_intelligence(result)

    if analysis["verification_result_sha256"] != digest:
        raise AnalysisIntegrityError(
            "Generated analysis digest mismatch"
        )

    if (
        analysis.get("advisory") is not True
        or analysis.get("execution_authorized") is not False
        or analysis.get("legal_compliance") != "NOT_DETERMINED"
        or analysis.get("independent_assurance") != "NOT_GRANTED"
    ):
        raise AnalysisIntegrityError(
            "Invalid advisory safeguards"
        )

    authorize_context(
        owner_id, session_id, login_hash
    )

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            current = require_completed_run(
                cur, owner_id, session_id, run_id
            )

            if result_digest(current["result"]) != digest:
                raise AnalysisIntegrityError(
                    "Verification changed during analysis"
                )

            cur.execute("""
                INSERT INTO intelligence_analyses (
                    run_id,
                    pipeline_version,
                    verification_result_sha256,
                    analysis
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (run_id) DO NOTHING
            """, (
                run_id,
                PIPELINE_VERSION,
                digest,
                Jsonb(analysis),
            ))

            if cur.rowcount == 1:
                audit(
                    cur,
                    owner_id,
                    "intelligence_analysis_generated",
                    str(run_id),
                    "success",
                )

            record = read_analysis(
                cur, run_id, digest
            )

            if record is None:
                raise AnalysisIntegrityError(
                    "Analysis persistence failed"
                )

            return {
                "session_id": session_id,
                "run_id": run_id,
                "status": "available",
                "intelligence": record["analysis"],
            }
