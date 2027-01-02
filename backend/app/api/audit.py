"""Evidence collection and controlled third-party audit access."""

import base64
import binascii
import json
import os

from uuid import UUID, uuid4

import psycopg

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict

from app.core.authorization import require_roles
from app.services.audit.integrity import (
    evidence_digest,
    verify_integrity,
)
from app.services.emissions.storage import query_measurements

router = APIRouter(
    prefix="/api/audit",
    tags=["Audit and Evidence"],
)

administrator = require_roles("administrator")
reviewer = require_roles("administrator", "auditor")


def actor_value(actor, key):
    if isinstance(actor, dict):
        return actor[key]
    return getattr(actor, key)


def connection():
    return psycopg.connect(
        os.environ["DATABASE_URL"],
        row_factory=dict_row,
    )


def record_event(conn, evidence_id, actor_id, event, details=None):
    conn.execute(
        """
        INSERT INTO assurance.evidence_events
        (id, evidence_id, actor_id, event_type, details)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            uuid4(), evidence_id, actor_id,
            event, Jsonb(details or {}),
        ),
    )


class EvidenceUpload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    media_type: str = Field(min_length=1, max_length=100)
    content_base64: str = Field(
        min_length=1, max_length=6990508
    )


class CollectionRequest(BaseModel):
    hours: int = Field(default=24, ge=1, le=8760)


class AccessRequest(BaseModel):
    auditor_id: UUID


def save_evidence(title, source, media_type, content, actor):
    if not 1 <= len(content) <= 5242880:
        raise HTTPException(422, "Invalid evidence size")

    evidence_id = uuid4()
    actor_id = actor_value(actor, "id")
    digest = evidence_digest(content)

    with connection() as conn:
        row = conn.execute(
            """
            INSERT INTO assurance.evidence
            (id, title, source, media_type, content,
             sha256, collected_by)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            RETURNING id, title, source, media_type,
                      sha256, collected_at
            """,
            (
                evidence_id, title, source,
                media_type, content, digest, actor_id,
            ),
        ).fetchone()

        record_event(
            conn, evidence_id, actor_id,
            "evidence_collected",
            {"sha256": digest, "source": source},
        )

    return row


def authorized_evidence(conn, evidence_id, actor):
    row = conn.execute(
        """
        SELECT e.*
        FROM assurance.evidence e
        WHERE e.id = %s
          AND (
            %s = 'administrator'
            OR EXISTS (
                SELECT 1 FROM assurance.evidence_access a
                WHERE a.evidence_id = e.id
                  AND a.auditor_id = %s
                  AND a.revoked_at IS NULL
            )
          )
        """,
        (
            evidence_id,
            actor_value(actor, "role"),
            actor_value(actor, "id"),
        ),
    ).fetchone()

    if row is None:
        raise HTTPException(404, "Evidence not available")

    return row


@router.post("/evidence", status_code=201)
def upload(payload: EvidenceUpload, actor=Depends(administrator)):
    try:
        content = base64.b64decode(
            payload.content_base64,
            validate=True,
        )
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(422, "Invalid base64") from exc

    return save_evidence(
        payload.title,
        "administrator_upload",
        payload.media_type,
        content,
        actor,
    )


@router.post("/collect/emissions", status_code=201)
def collect(payload: CollectionRequest, actor=Depends(administrator)):
    try:
        measurements = query_measurements(
            payload.hours, 10000
        )
    except Exception as exc:
        raise HTTPException(
            503, "Emissions source unavailable"
        ) from exc

    if not measurements:
        raise HTTPException(422, "No measurements available")

    if len(measurements) >= 10000:
        raise HTTPException(422, "Reduce collection window")

    content = json.dumps(
        {
            "source": "influxdb",
            "hours": payload.hours,
            "measurement_count": len(measurements),
            "measurements": measurements,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()

    return save_evidence(
        "Automated emissions evidence",
        "influxdb_collection",
        "application/json",
        content,
        actor,
    )


@router.get("/evidence")
def list_evidence(actor=Depends(reviewer)):
    with connection() as conn:
        return conn.execute(
            """
            SELECT e.id, e.title, e.source, e.media_type,
                   e.sha256, e.collected_at,
                   octet_length(e.content) AS size_bytes
            FROM assurance.evidence e
            WHERE %s = 'administrator'
               OR EXISTS (
                   SELECT 1 FROM assurance.evidence_access a
                   WHERE a.evidence_id = e.id
                     AND a.auditor_id = %s
                     AND a.revoked_at IS NULL
               )
            ORDER BY e.collected_at DESC
            LIMIT 100
            """,
            (
                actor_value(actor, "role"),
                actor_value(actor, "id"),
            ),
        ).fetchall()


@router.get("/evidence/{evidence_id}/content")
def content(evidence_id: UUID, actor=Depends(reviewer)):
    with connection() as conn:
        row = authorized_evidence(conn, evidence_id, actor)

        record_event(
            conn, evidence_id, actor_value(actor, "id"),
            "evidence_accessed",
        )

        return {
            "id": evidence_id,
            "media_type": row["media_type"],
            "sha256": row["sha256"],
            "content_base64": base64.b64encode(
                bytes(row["content"])
            ).decode(),
        }


@router.post("/evidence/{evidence_id}/verify")
def verify(evidence_id: UUID, actor=Depends(reviewer)):
    with connection() as conn:
        row = authorized_evidence(conn, evidence_id, actor)

        actual = evidence_digest(bytes(row["content"]))

        valid = verify_integrity(
            bytes(row["content"]), row["sha256"]
        )

        record_event(
            conn, evidence_id, actor_value(actor, "id"),
            "integrity_verified" if valid else "integrity_failed",
            {"actual_sha256": actual},
        )

        return {
            "evidence_id": evidence_id,
            "expected_sha256": row["sha256"],
            "actual_sha256": actual,
            "integrity_verified": valid,
            "assurance_granted": False,
        }


@router.post("/evidence/{evidence_id}/grant")
def grant(
    evidence_id: UUID,
    payload: AccessRequest,
    actor=Depends(administrator),
):
    with connection() as conn:
        authorized_evidence(conn, evidence_id, actor)

        auditor = conn.execute(
            """
            SELECT id FROM assurance.users
            WHERE id = %s AND role = 'auditor'
              AND is_active = true
            """,
            (payload.auditor_id,),
        ).fetchone()

        if not auditor:
            raise HTTPException(404, "Active auditor not found")

        conn.execute(
            """
            INSERT INTO assurance.evidence_access
            (evidence_id, auditor_id, granted_by)
            VALUES (%s,%s,%s)
            ON CONFLICT (evidence_id, auditor_id)
            DO UPDATE SET revoked_at = NULL,
                          granted_at = now(),
                          granted_by = EXCLUDED.granted_by
            """,
            (
                evidence_id,
                payload.auditor_id,
                actor_value(actor, "id"),
            ),
        )

        record_event(
            conn, evidence_id, actor_value(actor, "id"),
            "access_granted",
            {"auditor_id": str(payload.auditor_id)},
        )

    return {"access_granted": True}


@router.post("/evidence/{evidence_id}/revoke")
def revoke(
    evidence_id: UUID,
    payload: AccessRequest,
    actor=Depends(administrator),
):
    with connection() as conn:
        authorized_evidence(conn, evidence_id, actor)

        result = conn.execute(
            """
            UPDATE assurance.evidence_access
            SET revoked_at = now()
            WHERE evidence_id = %s
              AND auditor_id = %s
              AND revoked_at IS NULL
            """,
            (evidence_id, payload.auditor_id),
        )

        if result.rowcount == 0:
            raise HTTPException(404, "Active grant not found")

        record_event(
            conn, evidence_id, actor_value(actor, "id"),
            "access_revoked",
            {"auditor_id": str(payload.auditor_id)},
        )

    return {"access_revoked": True}


@router.get("/evidence/{evidence_id}/history")
def history(evidence_id: UUID, actor=Depends(administrator)):
    with connection() as conn:
        authorized_evidence(conn, evidence_id, actor)

        return conn.execute(
            """
            SELECT id, actor_id, event_type,
                   details, occurred_at
            FROM assurance.evidence_events
            WHERE evidence_id = %s
            ORDER BY occurred_at DESC, id DESC
            """,
            (evidence_id,),
        ).fetchall()


@router.post("/evidence/{evidence_id}/verify-blockchain")
def verify_blockchain_integrity(
    evidence_id: UUID,
    actor=Depends(reviewer),
):
    from app.services.blockchain import (
        query_blockchain,
        BlockchainUnavailable,
        BlockchainQueryFailed,
    )

    with connection() as conn:
        row = authorized_evidence(conn, evidence_id, actor)

        actual = evidence_digest(bytes(row["content"]))
        stored = row["sha256"].strip()

    try:
        anchor = query_blockchain(
            "read-anchor",
            str(evidence_id),
        )
    except BlockchainUnavailable as exc:
        raise HTTPException(
            503,
            "Blockchain service unavailable",
        ) from exc
    except BlockchainQueryFailed as exc:
        raise HTTPException(
            502,
            "Blockchain anchor could not be retrieved",
        ) from exc

    if not isinstance(anchor, dict):
        raise HTTPException(502, "Invalid blockchain response")

    if str(anchor.get("evidence_id", "")).lower() != str(evidence_id):
        raise HTTPException(502, "Blockchain evidence ID mismatch")

    ledger_digest = anchor.get("sha256")
    transaction_id = anchor.get("transaction_id")

    if not isinstance(ledger_digest, str) or not transaction_id:
        raise HTTPException(502, "Incomplete blockchain anchor")

    database_match = actual == stored
    blockchain_match = actual == ledger_digest

    verified = database_match and blockchain_match

    with connection() as conn:
        authorized_evidence(conn, evidence_id, actor)

        record_event(
            conn,
            evidence_id,
            actor_value(actor, "id"),
            "blockchain_integrity_verified"
            if verified
            else "blockchain_integrity_failed",
            {
                "actual_sha256": actual,
                "database_sha256": stored,
                "blockchain_sha256": ledger_digest,
                "transaction_id": transaction_id,
            },
        )

    return {
        "evidence_id": evidence_id,
        "actual_sha256": actual,
        "database_sha256": stored,
        "blockchain_sha256": ledger_digest,
        "database_integrity_verified": database_match,
        "blockchain_integrity_verified": blockchain_match,
        "integrity_verified": verified,
        "anchor_transaction_id": transaction_id,
        "anchored_at": anchor.get("anchored_at"),
        "assurance_granted": False,
    }
