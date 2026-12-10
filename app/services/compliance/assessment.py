from psycopg.rows import dict_row

from app.core.database import connect

from app.services.audit.evidence import evidence_digest

from app.services.compliance.register import (
    REQUIREMENTS,
    REGISTER_VERSION,
)


def evaluate(evidence):

    evidence = evidence or {}

    records = evidence.get("activity_records", [])

    scopes = {
        int(record["scope"])
        for record in records
    }

    results = []

    for requirement in REQUIREMENTS:

        kind = requirement["evidence"]

        status = "REVIEW_REQUIRED"

        detail = "Human assessment and supporting disclosure required."

        if kind in ("scope1", "scope2", "scope3"):

            scope = int(kind[-1])

            if scope not in scopes:
                status = "MISSING_EVIDENCE"
                detail = "No captured records for this emission scope."

            elif scope == 3:
                status = "PARTIAL_EVIDENCE"
                detail = (
                    "Freight estimates available. "
                    "Complete Scope 3 coverage not established."
                )

            else:
                status = "EVIDENCE_AVAILABLE"
                detail = (
                    "Captured emissions records available. "
                    "Materiality and completeness require review."
                )

        elif kind == "assurance":

            status = "MISSING_EVIDENCE"

            detail = (
                "Platform digital signatures are not "
                "independent assurance."
            )

        results.append({
            **requirement,
            "status": status,
            "detail": detail,
        })

    return results


def assess_period(period_id):

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT id, evidence, content_sha256, created_at
                FROM evidence_snapshots
                WHERE period_id = %s
                ORDER BY created_at DESC, id
                LIMIT 1
            """, (period_id,))

            snapshot = cur.fetchone()

    integrity = (
        snapshot is not None
        and evidence_digest(snapshot["evidence"])
            == snapshot["content_sha256"]
    )

    checks = evaluate(
        snapshot["evidence"]
        if integrity else None
    )

    counts = {}

    for item in checks:

        status = item["status"]

        counts[status] = counts.get(status, 0) + 1

    return {
        "period_id": period_id,
        "register_version": REGISTER_VERSION,
        "assessment_type": "Disclosure readiness screening",
        "legal_compliance": "NOT_DETERMINED",
        "applicability": "REQUIRES_HUMAN_REVIEW",
        "simulated": True,
        "independently_assured": False,
        "snapshot_id": snapshot["id"] if snapshot else None,
        "snapshot_created_at": (
            snapshot["created_at"] if snapshot else None
        ),
        "snapshot_integrity_valid": integrity,
        "counts": counts,
        "checks": checks,
        "limitations": [
            "Selected requirements only; not a complete legal checklist.",
            "Assessment uses a historical evidence snapshot.",
            "Collect a fresh snapshot after source data changes.",
            "Company jurisdiction, size and listing status require review.",
            "SEC rule status and EU reporting-year applicability require review.",
            "Evidence availability does not establish legal compliance.",
        ],
    }
