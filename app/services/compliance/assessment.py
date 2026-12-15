from psycopg.rows import dict_row

from app.core.database import connect

from app.services.audit.evidence import evidence_digest
from app.services.compliance.applicability import assess_applicability

from app.services.compliance.control_mapping import assess_mapped_controls

from app.services.compliance.register import (
    REQUIREMENTS,
    REGISTER_VERSION,
)


def evaluate(evidence):

    evidence = evidence if isinstance(evidence, dict) else {}
    records = evidence.get("activity_records", [])

    if not isinstance(records, list):
        records = []

    scopes = {
        record["scope"]
        for record in records
        if isinstance(record, dict)
        and type(record.get("scope")) is int
        and record["scope"] in (1, 2, 3)
    }

    technical = assess_mapped_controls(evidence)
    results = []

    for requirement in REQUIREMENTS:
        kind = requirement["evidence"]
        status = "REVIEW_REQUIRED"
        detail = "Human assessment and supporting disclosure required."

        supporting = [
            control for control in technical["controls"]
            if requirement["id"] in control["supported_requirements"]
        ]

        blockers = [
            control["control_id"]
            for control in supporting
            if control["status"] != "PASSED"
        ]

        if kind in ("scope1", "scope2", "scope3"):
            scope = int(kind[-1])

            if scope not in scopes:
                status = "MISSING_EVIDENCE"
                detail = "No valid captured records for this emission scope."

            elif blockers:
                status = "REVIEW_REQUIRED"
                detail = "Supporting technical controls require correction."

            elif scope == 3:
                status = "PARTIAL_EVIDENCE"
                detail = (
                    "Scope 3 records available. "
                    "Complete value-chain coverage not established."
                )

            else:
                status = "EVIDENCE_AVAILABLE"
                detail = (
                    "Captured records passed supporting technical controls. "
                    "Materiality and completeness require review."
                )

        elif kind == "assurance":
            status = "MISSING_EVIDENCE"
            detail = (
                "Platform digital signatures are not independent assurance."
            )

        results.append({
            **requirement,
            "status": status,
            "detail": detail,
            "supporting_controls": [
                control["control_id"] for control in supporting
            ],
            "blocking_controls": blockers,
            "legal_compliance": "NOT_DETERMINED",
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

            cur.execute("""
                SELECT updated_at
                FROM regulatory_profiles
                WHERE period_id = %s
            """, (period_id,))

            current_profile = cur.fetchone()

    integrity = (
        snapshot is not None
        and evidence_digest(snapshot["evidence"])
            == snapshot["content_sha256"]
    )

    captured_profile = (
        snapshot["evidence"].get("regulatory_profile")
        if integrity and isinstance(snapshot["evidence"], dict)
        else None
    )

    if not integrity:
        freshness = "UNAVAILABLE"
    elif current_profile is None:
        freshness = (
            "STALE" if captured_profile else "NO_PROFILE"
        )
    elif not isinstance(captured_profile, dict):
        freshness = "STALE"
    elif str(current_profile["updated_at"]) != str(
        captured_profile.get("updated_at")
    ):
        freshness = "STALE"
    else:
        freshness = "CURRENT"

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
        "regulatory_applicability": assess_applicability(
            snapshot["evidence"].get("regulatory_profile")
            if integrity and isinstance(snapshot["evidence"], dict)
            else None
        ),
        "simulated": True,
        "independently_assured": False,
        "snapshot_id": snapshot["id"] if snapshot else None,
        "snapshot_created_at": (
            snapshot["created_at"] if snapshot else None
        ),
        "snapshot_integrity_valid": integrity,
        "regulatory_profile_freshness": freshness,
        "fresh_snapshot_required": freshness == "STALE",
        "current_regulatory_assessment_available": (
            integrity and freshness == "CURRENT"
        ),
        "counts": counts,
        "checks": checks,
        "technical_verification": assess_mapped_controls(
            snapshot["evidence"] if integrity else None
        ),
        "limitations": [
            "Selected requirements only; not a complete legal checklist.",
            "Assessment uses a historical evidence snapshot.",
            "Collect a fresh snapshot after source data changes.",
            "Company jurisdiction, size and listing status require review.",
            "SEC rule status and EU reporting-year applicability require review.",
            "Evidence availability does not establish legal compliance.",
        ],
    }
