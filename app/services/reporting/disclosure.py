from decimal import Decimal

from app.services.compliance.calculation import (
    number as decimal,
    calculate_emissions,
    TOLERANCE,
)

from psycopg.rows import dict_row

from app.core.database import connect

from app.services.audit.evidence import (
    evidence_digest,
    json_safe,
)

from app.services.audit.signatures import (
    get_signed_package,
    verify_package,
)

from app.services.audit.trust import verification_public_key
from app.services.compliance.assessment import evaluate
from app.services.compliance.control_mapping import assess_mapped_controls
from app.services.compliance.applicability import assess_applicability

from app.services.compliance.register import REGISTER_VERSION


REPORT_VERSION = "carbon-disclosure-v2"

REFERENCES = [
    {
        "name": "GHG Protocol Corporate Standard",
        "url": "https://ghgprotocol.org/corporate-standard",
    },
    {
        "name": "GHG Protocol Scope 2 Guidance",
        "url": "https://ghgprotocol.org/scope-2-guidance",
    },
    {
        "name": "GHG Protocol Scope 3 Standard",
        "url": "https://ghgprotocol.org/standards-guidance",
    },
    {
        "name": "TCFD and IFRS S2",
        "url": "https://www.ifrs.org/sustainability/tcfd/",
    },
]


def inventory(evidence):

    totals = {
        1: Decimal("0"),
        2: Decimal("0"),
        3: Decimal("0"),
    }

    counts = {1: 0, 2: 0, 3: 0}

    factors = {}

    records = []

    seen = set()

    for record in evidence["activity_records"]:

        if record["id"] in seen:
            raise ValueError("Duplicate activity record")

        seen.add(record["id"])

        scope = int(record["scope"])

        if scope not in totals:
            raise ValueError("Invalid emission scope")

        quantity = decimal(record["quantity"])

        factor = decimal(
            record["kg_co2e_per_unit"]
        )

        calculated = calculate_emissions(quantity, factor)

        reported = decimal(
            record["emissions_tco2e"]
        )

        if abs(calculated - reported) > TOLERANCE:
            raise ValueError(
                "Activity emissions calculation mismatch"
            )

        totals[scope] += calculated

        counts[scope] += 1

        factors[
            (
                record["factor_id"],
                record["factor_version"],
            )
        ] = {
            "id": record["factor_id"],
            "version": record["factor_version"],
            "scope": scope,
            "activity_type": record["activity_type"],
            "unit": record["unit"],
            "kg_co2e_per_unit": factor,
            "source": record["factor_source"],
            "simulated": record["factor_simulated"],
        }

        records.append({
            "activity_id": record["id"],
            "scope": scope,
            "activity_type": record["activity_type"],
            "quantity": quantity,
            "unit": record["unit"],
            "factor_id": record["factor_id"],
            "factor_version": record["factor_version"],
            "emissions_tco2e": calculated,
            "source": record["source"],
            "simulated": record["simulated"],
        })

    captured = evidence["emissions"]

    for scope in totals:

        expected = decimal(
            captured[f"scope{scope}_tco2e"]
        )

        if abs(totals[scope] - expected) > TOLERANCE:
            raise ValueError(
                "Captured inventory totals do not reconcile"
            )

    gross = sum(totals.values())

    if abs(
        gross - decimal(captured["known_total_tco2e"])
    ) > TOLERANCE:
        raise ValueError("Gross emissions total mismatch")

    missing = [
        scope for scope in totals
        if not counts[scope]
    ]

    if sorted(captured["missing_scopes"]) != missing:
        raise ValueError("Scope coverage mismatch")

    if captured["credit_deductions_applied"] is not False:
        raise ValueError("Unexpected carbon credit deduction")

    return {
        "unit": "tCO2e",
        "scope1_tco2e": totals[1] if counts[1] else None,
        "scope2_tco2e": totals[2] if counts[2] else None,
        "scope3_tco2e": totals[3] if counts[3] else None,
        "known_gross_total_tco2e": gross,
        "missing_scopes": missing,
        "activity_counts": counts,
        "credit_deductions_applied": False,
        "calculation": (
            "Activity quantity multiplied by "
            "kgCO2e per unit, divided by 1000"
        ),
        "organizational_boundary": (
            "Single simulated reporting company; "
            "formal consolidation boundary not verified"
        ),
        "scope2_method": (
            "Illustrative electricity emission factor; "
            "market-based and location-based reporting "
            "requirements not fully established"
        ),
        "scope3_coverage": (
            "Captured freight estimates only; "
            "full value-chain inventory not established"
        ),
        "factors": list(factors.values()),
        "activity_records": records,
    }


def tcfd_disclosures(evidence, emissions):

    return [
        {
            "pillar": "Governance",
            "status": "REVIEW_REQUIRED",
            "available": [
                "Platform role-based access controls",
            ],
            "missing": [
                "Board oversight of climate risks",
                "Management responsibilities for climate matters",
            ],
            "note": (
                "Application access controls do not prove "
                "corporate climate governance."
            ),
        },
        {
            "pillar": "Strategy",
            "status": "REVIEW_REQUIRED",
            "available": [
                "Reporting-period emissions inventory",
            ],
            "missing": [
                "Climate risks and opportunities by time horizon",
                "Business and financial planning impacts",
                "Climate scenario analysis and strategic resilience",
            ],
        },
        {
            "pillar": "Risk Management",
            "status": "PARTIAL_EVIDENCE",
            "available": [
                "Automated data integrity checks",
                "Evidence-based discrepancy findings",
                "Telemetry anomaly assessment capability",
            ],
            "recorded_findings": len(evidence["findings"]),
            "missing": [
                "Corporate climate risk identification process",
                "Climate risk assessment and mitigation process",
                "Integration with enterprise risk management",
            ],
            "note": (
                "Technical anomaly detection does not replace "
                "enterprise climate risk management."
            ),
        },
        {
            "pillar": "Metrics and Targets",
            "status": "PARTIAL_EVIDENCE",
            "available": [
                "Captured Scope 1, Scope 2 and Scope 3 records",
                "Traceable emission factors",
                "Gross emissions without credit deductions",
            ],
            "known_gross_total_tco2e": (
                emissions["known_gross_total_tco2e"]
            ),
            "missing_scopes": emissions["missing_scopes"],
            "missing": [
                "Complete Scope 3 category coverage",
                "Formal climate-related performance targets",
                "Verified performance against established targets",
                "Other applicable climate-related metrics",
            ],
        },
    ]


def generate_report(period_id, snapshot_id=None):

    if snapshot_id is None:

        with connect() as conn:
            with conn.cursor(row_factory=dict_row) as cur:

                cur.execute("""
                    SELECT e.id
                    FROM evidence_snapshots e
                    JOIN evidence_signatures s
                        ON s.snapshot_id = e.id
                    WHERE e.period_id = %s
                    ORDER BY e.created_at DESC, e.id
                    LIMIT 1
                """, (period_id,))

                row = cur.fetchone()

        if row is None:
            raise LookupError(
                "No signed evidence for this reporting period"
            )

        snapshot_id = row["id"]

    package = get_signed_package(
        period_id,
        snapshot_id,
    )

    if package is None:
        raise LookupError("Signed evidence not found")

    verification = verify_package(
        package,
        verification_public_key(),
    )

    if not verification["verified"]:
        raise ValueError(
            "Cannot generate report from invalid signed evidence"
        )

    snapshot = package["snapshot"]

    evidence = snapshot["evidence"]

    emissions = inventory(evidence)

    regulatory_checks = evaluate(evidence)

    counts = {}

    for check in regulatory_checks:

        status = check["status"]

        counts[status] = counts.get(status, 0) + 1

    period = evidence["period"]

    report = json_safe({
        "schema_version": REPORT_VERSION,
        "document_type": "Draft climate disclosure",
        "status": "DRAFT_REQUIRES_REVIEW",
        "company": {
            "id": period["company_id"],
            "name": period["company_name"],
            "industry": period["industry"],
            "simulated": period["simulated"],
        },
        "reporting_period": {
            "id": period_id,
            "start_date": period["start_date"],
            "end_date": period["end_date"],
        },
        "ghg_protocol": emissions,
        "tcfd": tcfd_disclosures(
            evidence,
            emissions,
        ),
        "regulatory_readiness": {
            "register_version": REGISTER_VERSION,
            "legal_compliance": "NOT_DETERMINED",
            "applicability": "REQUIRES_HUMAN_REVIEW",
            "counts": counts,
            "checks": regulatory_checks,
            "technical_verification": assess_mapped_controls(evidence),
            "regulatory_applicability": assess_applicability(
                evidence.get("regulatory_profile")
            ),
        },
        "evidence": {
            "snapshot_id": snapshot["id"],
            "snapshot_created_at": snapshot["created_at"],
            "content_sha256": snapshot["content_sha256"],
            "signature": package["signature"],
            "verification": verification,
            "activity_count": len(
                evidence["activity_records"]
            ),
            "telemetry_count": len(
                evidence["telemetry_events"]
            ),
            "freight_estimates": evidence["scope3_estimates"],
            "finding_count": len(evidence["findings"]),
        },
        "references": REFERENCES,
        "limitations": [
            "Academic demonstration using simulated data.",
            "Not a statutory disclosure or regulatory filing.",
            "Selected TCFD and GHG Protocol reporting elements.",
            "IFRS S2 builds upon the TCFD recommendations.",
            "Full standards conformity has not been established.",
            "Independent assurance has not been granted.",
            "Evidence reflects the selected signed snapshot.",
            "Regulatory applicability requires specialist review.",
            "Carbon credits are not deducted from gross emissions.",
            *evidence["limitations"],
        ],
    })

    return {
        "report_id": "RPT-" + evidence_digest(report),
        "report_sha256": evidence_digest(report),
        "report": report,
    }
