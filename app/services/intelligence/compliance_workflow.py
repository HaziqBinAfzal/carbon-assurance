"""Read-only regulatory disclosure readiness assessment."""

import csv
import hashlib
import io
import re
import json

from time import perf_counter
from app.services.compliance.assessment import assess_period
from app.services.compliance.register import SOURCES

WORKFLOW_ID = "regulatory_readiness_review"


def validate_compliance_csv(raw):
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= 4096:
        raise ValueError("Invalid request size")

    try:
        rows = list(csv.reader(
            io.StringIO(raw.decode("utf-8-sig")),
            strict=True,
        ))
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("Invalid CSV") from exc

    if (
        len(rows) != 2
        or rows[0] != ["period_id"]
        or len(rows[1]) != 1
        or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", rows[1][0]
        )
    ):
        raise ValueError("Expected a valid reporting period")

    return {"period_id": rows[1][0]}


def execute_compliance_csv(raw):
    started = perf_counter()
    request = validate_compliance_csv(raw)
    trace = []

    def stage(name, status, result, began):
        trace.append({
            "stage": name,
            "status": status,
            "result": result,
            "duration_ms": round(
                (perf_counter() - began) * 1000, 3
            ),
        })

    stage("schema_validation", "passed", request, started)

    began = perf_counter()
    assessment = assess_period(request["period_id"])

    timestamp = assessment.get("snapshot_created_at")
    if timestamp is not None:
        assessment["snapshot_created_at"] = timestamp.isoformat()

    json.dumps(assessment, allow_nan=False)

    stage(
        "snapshot_integrity",
        "passed" if assessment["snapshot_integrity_valid"]
        else "flagged",
        {
            "snapshot_id": assessment["snapshot_id"],
            "integrity_valid": assessment["snapshot_integrity_valid"],
        },
        began,
    )

    began = perf_counter()

    stage(
        "regulatory_register_review",
        "completed",
        {
            "sources": SOURCES,
            "live_status_verified": False,
        },
        began,
    )

    began = perf_counter()

    stage(
        "disclosure_readiness",
        "completed" if assessment["snapshot_integrity_valid"]
        else "pending",
        assessment,
        began,
    )

    stage(
        "legal_applicability_review",
        "pending",
        {"legal_compliance": "NOT_DETERMINED"},
        perf_counter(),
    )

    return {
        "schema_version": "veridian-compliance-v1",
        "workflow": WORKFLOW_ID,
        "status": "review_required",
        **request,
        "request_sha256": hashlib.sha256(raw).hexdigest(),
        "assessment": assessment,
        "sources": SOURCES,
        "live_regulatory_status_verified": False,
        "regulatory_compliance": "not_determined",
        "independent_assurance": "not_granted",
        "human_review_required": True,
        "execution_trace": trace,
        "duration_ms": round(
            (perf_counter() - started) * 1000, 3
        ),
    }


def summarize_compliance(result):
    counts = result["assessment"]["counts"]
    return (
        f"Disclosure readiness reviewed for {result['period_id']}. "
        f"Evidence assessment: {counts}. "
        "Regulatory applicability and legal compliance require "
        "human review. Current legal status has not been verified."
    )
