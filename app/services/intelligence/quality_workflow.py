"""Read-only inspection of trusted software quality reports."""

import hashlib
import json
import re

from pathlib import Path
from time import perf_counter

WORKFLOW_ID = "software_quality_review"
REPORT_PATH = Path("/run/veridian-quality/report.json")


def validate_quality_csv(raw):
    if raw not in (
        b"report\nlatest\n",
        b"report\r\nlatest\r\n",
    ):
        raise ValueError("Expected report CSV with value latest")

    return {"report": "latest"}


def execute_quality_csv(raw):
    started = perf_counter()
    validate_quality_csv(raw)

    try:
        with REPORT_PATH.open("rb") as handle:
            content = handle.read(1048577)

        if len(content) > 1048576:
            raise ValueError("Quality report too large")

        report = json.loads(content)

    except (OSError, ValueError) as exc:
        raise ValueError("Quality report unavailable or invalid") from exc

    if not isinstance(report, dict):
        raise ValueError("Invalid quality report")

    if (
        report.get("schema_version") != "veridian-quality-v1"
        or report.get("status") != "passed"
        or not re.fullmatch(
            r"[a-f0-9]{40}", str(report.get("source_commit", ""))
        )
        or report.get("stages_passed") != 9
    ):
        raise ValueError("Unrecognized quality gate report")

    return {
        "schema_version": "veridian-quality-review-v1",
        "workflow": WORKFLOW_ID,
        "status": "historical_gate_passed",
        "request_sha256": hashlib.sha256(raw).hexdigest(),
        "report_sha256": hashlib.sha256(content).hexdigest(),
        "quality_report": report,
        "tests_executed_now": False,
        "current_build_verified": False,
        "report_signature_verified": False,
        "human_review_required": True,
        "execution_trace": [
            {
                "stage": "quality_report_retrieval",
                "status": "completed",
                "result": report,
                "duration_ms": round(
                    (perf_counter() - started) * 1000, 3
                ),
            },
            {
                "stage": "current_build_verification",
                "status": "pending",
                "result": {
                    "tests_executed_now": False,
                    "current_build_verified": False,
                },
                "duration_ms": 0,
            },
        ],
        "duration_ms": round(
            (perf_counter() - started) * 1000, 3
        ),
    }


def summarize_quality(result):
    report = result["quality_report"]
    return (
        f"Historical quality gate: {report['stages_passed']}/9 "
        f"stages passed for commit {report['source_commit']}. "
        "Tests were not rerun by this request. "
        "Current build integrity requires separate verification."
    )
