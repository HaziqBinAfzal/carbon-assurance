"""Evidence-grounded regulatory readiness comparison."""

from collections import Counter

from app.services.intelligence.requirement_mapping import fingerprint


def build_regulatory_comparison(result, assessment, output):
    recorded = result["assessment"]
    integrity = recorded["snapshot_integrity_valid"]

    if type(integrity) is not bool:
        raise ValueError("Invalid snapshot integrity")

    freshness = recorded.get(
        "regulatory_profile_freshness", "UNAVAILABLE"
    )

    output["status"] = (
        "TECHNICAL_COMPARISON_AVAILABLE"
        if integrity else "ADDITIONAL_EVIDENCE_REQUIRED"
    )

    output["frameworks"] = [
        {
            "framework": name,
            "assessment_type": "DISCLOSURE_READINESS",
            "formal_conformance": "NOT_DETERMINED",
        }
        for name in ("GHG Protocol", "TCFD", "SEC", "EU CSRD")
    ]

    output["snapshot"] = {
        "snapshot_id": recorded.get("snapshot_id"),
        "snapshot_created_at": recorded.get("snapshot_created_at"),
        "integrity_valid": integrity,
        "profile_freshness": freshness,
        "fresh_snapshot_required": freshness == "STALE",
    }

    output["live_regulatory_status_verified"] = False

    expectations = {
        "REG-001": (
            "Reporting evidence should originate from an "
            "integrity-checked snapshot."
        ),
        "REG-002": (
            "Disclosure readiness should be supported by "
            "documented evidence and reviewed findings."
        ),
        "REG-003": (
            "Current regulatory status should be confirmed "
            "against official publications."
        ),
        "REG-004": (
            "Mandatory reporting applicability should be "
            "established for the entity and reporting period."
        ),
    }

    for control in assessment["controls"]:
        cid = control["control_id"]

        if cid not in expectations:
            continue

        output["comparisons"].append({
            "control_id": cid,
            "title": control["name"],
            "expected": expectations[cid],
            "actual": control["detail"],
            "status": control["status"],
            "corrective_action": control.get("corrective_action"),
            "references": [],
            "requirement_review_status": "PENDING",
            "formal_clause_assessment": "NOT_PERFORMED",
        })

    checks = recorded.get("checks", [])

    if not isinstance(checks, list):
        raise ValueError("Invalid disclosure checks")

    output["disclosure_checks"] = []
    output["supporting_technical_controls"] = []
    output["recorded_applicability"] = {}

    if integrity:
        for check in checks:
            if not isinstance(check, dict):
                raise ValueError("Invalid disclosure check")

            output["disclosure_checks"].append({
                **check,
                "legal_compliance": "NOT_DETERMINED",
                "formal_clause_assessment": "NOT_PERFORMED",
                "evidence_scope": "HISTORICAL_SNAPSHOT",
            })

        technical = recorded.get("technical_verification", {})

        output["supporting_technical_controls"] = [
            {
                **control,
                "legal_compliance": "NOT_DETERMINED",
            }
            for control in technical.get("controls", [])
        ]

        applicability = recorded.get(
            "regulatory_applicability", {}
        )

        output["recorded_applicability"] = {
            "historical_screening": applicability,
            "profile_freshness": freshness,
            "current_legal_applicability": "NOT_DETERMINED",
            "human_review_required": True,
        }

    counts = Counter(
        item.get("status", "UNKNOWN")
        for item in output["disclosure_checks"]
    )

    output["disclosure_counts"] = dict(counts)

    output["metrics"] = [
        {
            "id": "disclosure_checks",
            "label": "Recorded disclosure checks",
            "value": str(len(output["disclosure_checks"])),
            "unit": "checks",
        },
        {
            "id": "technical_controls",
            "label": "Supporting technical controls",
            "value": str(
                len(output["supporting_technical_controls"])
            ),
            "unit": "controls",
        },
    ]

    output["limitations"] = [
        "This is disclosure readiness screening.",
        "Current legal status has not been independently verified.",
        "Historical evidence does not establish current applicability.",
        "Evidence availability does not establish legal compliance.",
        "Independent assurance has not been granted.",
    ]

    if not integrity:
        output["limitations"].append(
            "Snapshot evidence withheld because integrity "
            "could not be established."
        )

    if freshness == "STALE":
        output["limitations"].append(
            "The regulatory profile changed after snapshot creation."
        )

    from app.services.intelligence.disclosure_comparison import (
        build_disclosure_comparisons,
    )

    disclosure = build_disclosure_comparisons(recorded)

    output["comparisons"].extend(disclosure)

    output["framework_counts"] = {}

    for item in disclosure:
        framework = item["framework"]
        status = item["status"]

        counts = output["framework_counts"].setdefault(
            framework, {}
        )

        counts[status] = counts.get(status, 0) + 1

    output["comparison_sha256"] = fingerprint(output)

    return output
