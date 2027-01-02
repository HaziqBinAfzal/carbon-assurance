"""Regulatory sources and sustainability report preparation."""

import json
import hashlib

from uuid import UUID, uuid4
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from psycopg.types.json import Jsonb

from app.core.authorization import require_roles
from app.api.audit import (
    connection,
    authorized_evidence,
    actor_value,
)
from app.services.audit.integrity import verify_integrity
from app.services.regulatory.reporting import generate_report

router = APIRouter(
    prefix="/api/regulatory",
    tags=["Regulatory Reporting"],
    dependencies=[Depends(require_roles("administrator"))],
)

administrator = require_roles("administrator")


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    framework: Literal["GHG_PROTOCOL", "TCFD"]
    evidence_id: UUID


def digest_report(report):
    return hashlib.sha256(
        json.dumps(
            report,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
    ).hexdigest()


@router.get("/sources")
def sources():
    with connection() as conn:
        return conn.execute(
            """
            SELECT * FROM assurance.regulatory_sources
            ORDER BY id
            """
        ).fetchall()


@router.post("/reports", status_code=201)
def create_report(payload: ReportRequest, actor=Depends(administrator)):
    with connection() as conn:
        evidence = authorized_evidence(
            conn, payload.evidence_id, actor
        )

        raw = bytes(evidence["content"])

        if not verify_integrity(raw, evidence["sha256"]):
            raise HTTPException(409, "Evidence integrity failed")

        if evidence["source"] != "influxdb_collection":
            raise HTTPException(422, "Invalid evidence source")

        try:
            report = generate_report(
                payload.framework,
                payload.evidence_id,
                evidence["sha256"],
                json.loads(raw),
            )
        except (ValueError, KeyError, ArithmeticError) as exc:
            raise HTTPException(422, "Invalid report evidence") from exc

        report_id = uuid4()
        actor_id = actor_value(actor, "id")
        digest = digest_report(report)

        conn.execute(
            """
            INSERT INTO assurance.sustainability_reports
            (id, framework, evidence_id, report,
             report_sha256, generated_by)
            VALUES (%s,%s,%s,%s,%s,%s)
            """,
            (
                report_id, payload.framework,
                payload.evidence_id, Jsonb(report),
                digest, actor_id,
            ),
        )

        conn.execute(
            """
            INSERT INTO assurance.report_events
            (id, report_id, actor_id, event_type, details)
            VALUES (%s,%s,%s,%s,%s)
            """,
            (
                uuid4(), report_id, actor_id,
                "report_generated",
                Jsonb({"sha256": digest}),
            ),
        )

    return {
        "id": report_id,
        "sha256": digest,
        "report": report,
    }


@router.get("/reports")
def list_reports():
    with connection() as conn:
        return conn.execute(
            """
            SELECT id, framework, evidence_id,
                   report_sha256, generated_at
            FROM assurance.sustainability_reports
            ORDER BY generated_at DESC
            LIMIT 100
            """
        ).fetchall()


@router.get("/reports/{report_id}")
def read_report(report_id: UUID):
    with connection() as conn:
        row = conn.execute(
            """
            SELECT * FROM assurance.sustainability_reports
            WHERE id = %s
            """,
            (report_id,),
        ).fetchone()

        if not row:
            raise HTTPException(404, "Report not found")

        if digest_report(row["report"]) != row["report_sha256"]:
            raise HTTPException(409, "Report integrity failed")

        return {
            **row,
            "integrity_verified": True,
        }


@router.get("/reports/{report_id}/history")
def history(report_id: UUID):
    with connection() as conn:
        return conn.execute(
            """
            SELECT * FROM assurance.report_events
            WHERE report_id = %s
            ORDER BY occurred_at DESC
            """,
            (report_id,),
        ).fetchall()


from app.services.regulatory.monitoring import check_source
from pydantic import Field


@router.post("/sources/{source_id}/check")
def monitor_source(source_id: str):
    with connection() as conn:
        source = conn.execute(
            """
            SELECT * FROM assurance.regulatory_sources
            WHERE id = %s
            FOR UPDATE
            """,
            (source_id,),
        ).fetchone()

        if not source:
            raise HTTPException(404, "Source not found")

        result = check_source(
            source["source_url"],
            source["content_sha256"],
        )

        conn.execute(
            """
            UPDATE assurance.regulatory_sources
            SET last_checked_at = %s,
                last_http_status = %s,
                content_sha256 = %s,
                monitoring_status = %s
            WHERE id = %s
            """,
            (
                result["checked_at"],
                result["http_status"],
                result["sha256"],
                result["status"],
                source_id,
            ),
        )

        conn.execute(
            """
            INSERT INTO assurance.regulatory_checks
            (id, source_id, checked_at, http_status,
             content_sha256, status)
            VALUES (%s,%s,%s,%s,%s,%s)
            """,
            (
                uuid4(),
                source_id,
                result["checked_at"],
                result["http_status"],
                result["sha256"],
                result["status"],
            ),
        )

    return {
        **result,
        "source_id": source_id,
        "legal_change_confirmed": False,
        "compliance_status": "not_determined",
    }


@router.get("/sources/{source_id}/history")
def source_history(source_id: str):
    with connection() as conn:
        return conn.execute(
            """
            SELECT * FROM assurance.regulatory_checks
            WHERE source_id = %s
            ORDER BY checked_at DESC
            LIMIT 100
            """,
            (source_id,),
        ).fetchall()


class SubmissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    destination: str = Field(min_length=1, max_length=100)


@router.post("/reports/{report_id}/submit", status_code=201)
def submit_report(
    report_id: UUID,
    payload: SubmissionRequest,
    actor=Depends(administrator),
):
    with connection() as conn:
        report = conn.execute(
            """
            SELECT * FROM assurance.sustainability_reports
            WHERE id = %s
            """,
            (report_id,),
        ).fetchone()

        if not report:
            raise HTTPException(404, "Report not found")

        if digest_report(report["report"]) != report["report_sha256"]:
            raise HTTPException(409, "Report integrity failed")

        submission_id = uuid4()
        actor_id = actor_value(actor, "id")

        conn.execute(
            """
            INSERT INTO assurance.report_submissions
            (id, report_id, destination, submitted_by, status)
            VALUES (%s,%s,%s,%s,'internal_review_requested')
            """,
            (
                submission_id,
                report_id,
                payload.destination,
                actor_id,
            ),
        )

        conn.execute(
            """
            INSERT INTO assurance.report_events
            (id, report_id, actor_id, event_type, details)
            VALUES (%s,%s,%s,%s,%s)
            """,
            (
                uuid4(),
                report_id,
                actor_id,
                "internal_review_requested",
                Jsonb({
                    "submission_id": str(submission_id),
                    "destination": payload.destination,
                    "report_sha256": report["report_sha256"],
                    "external_submission": False,
                }),
            ),
        )

    return {
        "submission_id": submission_id,
        "report_id": report_id,
        "status": "internal_review_requested",
        "external_submission": False,
        "regulator_receipt": None,
        "assurance_granted": False,
    }


@router.get("/submissions")
def submissions():
    with connection() as conn:
        return conn.execute(
            """
            SELECT * FROM assurance.report_submissions
            ORDER BY submitted_at DESC
            LIMIT 100
            """
        ).fetchall()
