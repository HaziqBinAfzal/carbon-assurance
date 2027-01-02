"""Evidence-backed sustainability reporting preparation."""

from decimal import Decimal
from datetime import datetime, timezone


def generate_report(framework, evidence_id, evidence_hash, document):
    if framework not in {"GHG_PROTOCOL", "TCFD"}:
        raise ValueError("Unsupported framework")

    totals = {}
    counts = {}

    measurements = document.get("measurements", [])

    if not measurements:
        raise ValueError("No emissions evidence")

    for row in measurements:
        scope = str(row["scope"])

        if scope not in {"1", "2", "3"}:
            raise ValueError("Invalid emissions scope")

        amount = Decimal(str(row["kg_co2e"]))

        if not amount.is_finite() or amount < 0:
            raise ValueError("Invalid emissions measurement")

        totals[scope] = totals.get(scope, Decimal(0)) + amount
        counts[scope] = counts.get(scope, 0) + 1

    inventory = []

    for scope in ("1", "2", "3"):
        total = totals.get(scope)

        inventory.append({
            "scope": int(scope),
            "measurement_count": counts.get(scope, 0),
            "kg_co2e": str(total) if total is not None else None,
            "tonnes_co2e": (
                str(total / Decimal(1000))
                if total is not None else None
            ),
            "status": (
                "evidence_available"
                if total is not None
                else "missing_evidence"
            ),
        })

    gaps = [
        "Organizational boundary not independently verified",
        "Reporting period completeness not established",
        "Emission factors require independent validation",
        "External assurance not obtained",
    ]

    if "3" not in totals:
        gaps.append("Scope 3 inventory incomplete")

    report = {
        "framework": framework,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "evidence_id": str(evidence_id),
        "evidence_sha256": evidence_hash,
        "measurement_count": len(measurements),
        "collection_window_hours": document.get("hours"),
        "emissions_inventory": inventory,
        "recorded_total_kg_co2e": str(sum(totals.values())),
        "inventory_complete": False,
        "reporting_gaps": gaps,
        "report_status": "draft",
        "compliance_status": "not_determined",
        "assurance_granted": False,
        "demonstration_only": True,
    }

    report["readiness_checks"] = {
        "scope_1_evidence": "available" if "1" in totals else "missing",
        "scope_2_evidence": "available" if "2" in totals else "missing",
        "scope_3_evidence": "available" if "3" in totals else "missing",
        "organizational_boundary": "requires_review",
        "reporting_period": "requires_review",
        "emission_factors": "requires_review",
        "external_assurance": "not_obtained",
    }
    report["policy_screening"] = {
        "method": "evidence_readiness_v1",
        "jurisdictions": {
            name: {"applicability": "requires_review", "compliance": "not_determined",
                   "missing_scope_evidence": [int(scope) for scope in ("1", "2", "3") if scope not in totals]}
            for name in ("SEC", "CSRD")
        },
        "limitations": "Inventory readiness only; legal applicability and disclosure obligations require review.",
    }
    if framework == "TCFD":
        report["disclosure_sections"] = {
            "governance": {
                "status": "requires_corporate_disclosure",
                "required_evidence": ["Board oversight", "Management responsibilities"]
            },
            "strategy": {
                "status": "requires_climate_risk_assessment",
                "required_evidence": ["Climate risks and opportunities", "Scenario analysis", "Financial impacts"]
            },
            "risk_management": {
                "status": "requires_documented_risk_process",
                "required_evidence": ["Risk identification", "Risk management", "Enterprise risk integration"]
            },
            "metrics_and_targets": {
                "status": "partial_evidence_available",
                "emissions_inventory": inventory,
                "targets_verified": False,
            },
        }

    return report
