"""Owner-scoped intelligence persistence."""

import hashlib

from uuid import uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect
from app.core.security import audit

from app.services.intelligence.evidence_ingestion import (
    verify_electricity_csv,
)


class SessionNotFound(LookupError):
    pass


def validate_text(value, maximum):
    if not isinstance(value, str):
        raise ValueError("Expected text")

    value = value.strip()

    if not value or len(value) > maximum or "\x00" in value:
        raise ValueError("Invalid text length or content")

    return value


def require_owner(cur, owner_id, session_id):
    cur.execute("""
        SELECT id, owner_id, title, created_at, updated_at
        FROM intelligence_sessions
        WHERE id = %s AND owner_id = %s
    """, (session_id, owner_id))

    session = cur.fetchone()

    if session is None:
        raise SessionNotFound("Session not found")

    return session


def create_session(owner_id, title):
    title = validate_text(title, 200)

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                INSERT INTO intelligence_sessions (
                    id, owner_id, title
                )
                VALUES (%s, %s, %s)
                RETURNING *
            """, (uuid4(), owner_id, title))

            session = cur.fetchone()

            audit(
                cur,
                owner_id,
                "intelligence_session_created",
                str(session["id"]),
                "success",
            )

            return session


def list_sessions(owner_id):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT id, title, created_at, updated_at
                FROM intelligence_sessions
                WHERE owner_id = %s
                ORDER BY updated_at DESC, id
                LIMIT 100
            """, (owner_id,))

            return cur.fetchall()


def get_session(owner_id, session_id):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            session = require_owner(
                cur, owner_id, session_id
            )

            cur.execute("""
                SELECT id, role, content, created_at
                FROM intelligence_messages
                WHERE session_id = %s
                ORDER BY created_at, id
            """, (session_id,))

            session["messages"] = cur.fetchall()

            cur.execute("""
                SELECT id, filename, media_type,
                       content_sha256, size_bytes, created_at
                FROM intelligence_evidence
                WHERE session_id = %s
                ORDER BY created_at, id
            """, (session_id,))

            session["evidence"] = cur.fetchall()

            cur.execute("""
                SELECT id, evidence_id, workflow,
                       status, result, created_at,
                       completed_at
                FROM intelligence_runs
                WHERE session_id = %s
                ORDER BY created_at, id
            """, (session_id,))

            session["runs"] = cur.fetchall()

            return session


def execute_verification(
    owner_id,
    session_id,
    instruction,
    filename,
    raw,
):
    instruction = validate_text(instruction, 32000)
    filename = validate_text(filename, 255)

    if "/" in filename or "\\" in filename:
        raise ValueError("Invalid filename")

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            require_owner(cur, owner_id, session_id)

            result = verify_electricity_csv(raw)

            digest = hashlib.sha256(raw).hexdigest()

            cur.execute("""
                INSERT INTO intelligence_evidence (
                    id, session_id, filename, media_type,
                    content, content_sha256, size_bytes
                )
                VALUES (%s, %s, %s, 'text/csv', %s, %s, %s)
                ON CONFLICT (
                    session_id, content_sha256
                ) DO NOTHING
            """, (
                uuid4(),
                session_id,
                filename,
                raw,
                digest,
                len(raw),
            ))

            cur.execute("""
                SELECT id, content
                FROM intelligence_evidence
                WHERE session_id = %s
                    AND content_sha256 = %s
            """, (session_id, digest))

            evidence = cur.fetchone()

            if bytes(evidence["content"]) != raw:
                raise RuntimeError("Evidence integrity mismatch")

            run_id = uuid4()

            cur.execute("""
                INSERT INTO intelligence_runs (
                    id, session_id, evidence_id,
                    workflow, status, result,
                    started_at, completed_at
                )
                VALUES (
                    %s, %s, %s, %s, 'completed',
                    %s, NOW(), NOW()
                )
            """, (
                run_id,
                session_id,
                evidence["id"],
                result["workflow"],
                Jsonb(result),
            ))

            for sequence, event in enumerate(
                result["execution_trace"], start=1
            ):
                cur.execute("""
                    INSERT INTO intelligence_events (
                        run_id, sequence, stage,
                        status, payload, duration_ms
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (
                    run_id,
                    sequence,
                    event["stage"],
                    event["status"],
                    Jsonb(event["result"]),
                    event["duration_ms"],
                ))

            summary = (
                f"Calculated emissions: "
                f"{result['calculated_tco2e']} tCO2e. "
                f"Reported emissions: "
                f"{result['reported_tco2e']} tCO2e. "
                f"Finding: {result['finding']}. "
                "Independent assurance has not been granted."
            )

            for role, content in (
                ("user", instruction),
                ("assistant", summary),
            ):
                cur.execute("""
                    INSERT INTO intelligence_messages (
                        id, session_id, role, content,
                        created_at
                    )
                    VALUES (%s, %s, %s, %s, clock_timestamp())
                """, (
                    uuid4(),
                    session_id,
                    role,
                    content,
                ))

            cur.execute("""
                UPDATE intelligence_sessions
                SET updated_at = clock_timestamp()
                WHERE id = %s AND owner_id = %s
            """, (session_id, owner_id))

            audit(
                cur,
                owner_id,
                "intelligence_verification_completed",
                str(run_id),
                "success",
            )

            return {
                "session_id": session_id,
                "run_id": run_id,
                "evidence_id": evidence["id"],
                "result": result,
            }
