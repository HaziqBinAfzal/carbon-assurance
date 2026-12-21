"""Deterministic expected-versus-actual evidence comparison."""

from decimal import Decimal, localcontext

from app.services.intelligence.requirement_mapping import (
    fingerprint,
)

COMPARISON_VERSION = "veridian-evidence-comparison-v1"

ENERGY_WORKFLOWS = frozenset({
    "scope1_natural_gas_verification",
    "scope2_electricity_verification",
})



ADDITIONAL_EXPECTATIONS = {
    "carbon_credit_inspection": {
        "LEDGER-001": "Both Fabric organizations should return consistent ledger records.",
        "LEDGER-002": "Credit lifecycle and origin records should remain internally consistent.",
        "LEDGER-003": "Issued quantities must remain within approved internal allocations.",
        "LEDGER-004": "Simulated registries should contain no conflicting project and vintage registrations.",
        "LEDGER-005": "External uniqueness requires authoritative external registry reconciliation.",
        "LEDGER-006": "External certification requires independently authenticated certification evidence.",
    },
    "greenwashing_claim_analysis": {
        "CLAIM-001": "Sustainability claims should contain measurable assertions.",
        "CLAIM-002": "Numerical claims should agree with supporting emissions records.",
        "CLAIM-003": "Machine learning findings require representative validation and human review.",
        "CLAIM-004": "Industry comparisons require comparable units, boundaries and reporting periods.",
        "CLAIM-005": "Fraud conclusions require independent investigation beyond numerical inconsistencies.",
    },
    "evidence_assurance_review": {
        "AUDIT-001": "Evidence fingerprints, signatures and trusted identities should verify successfully.",
        "AUDIT-002": "Original evidence sources require independent authentication.",
        "AUDIT-003": "Independent assurance requires review by an appropriately qualified reviewer.",
    },
    "software_quality_review": {
        "QUALITY-001": "Historical quality reports should document completed validation gates.",
        "QUALITY-002": "Current release quality should be demonstrated by tests against the current build.",
        "QUALITY-003": "Quality report provenance should be independently established.",
    },
}


def build_additional_comparison(result, assessment, output):
    workflow = result["workflow"]
    expectations = ADDITIONAL_EXPECTATIONS[workflow]

    mapping = assessment["requirement_mapping"]

    if mapping["result_sha256"] != fingerprint(result):
        raise ValueError("Requirement mapping digest mismatch")

    references = {
        item["control_id"]: item.get("references", [])
        for item in mapping["mappings"]
    }

    controls = assessment["controls"]

    if {c["control_id"] for c in controls} != set(expectations):
        raise ValueError("Unexpected technical control register")

    for control in controls:
        cid = control["control_id"]
        actual = control["detail"]

        if cid == "LEDGER-001":
            actual += " Peer result: " + str(result["peer_consistency"])

        elif cid == "LEDGER-004":
            actual += " Decision: " + str(
                result["test_registry_reconciliation"].get("decision")
            )

        elif cid == "CLAIM-004":
            actual += " Recorded benchmark status: " + str(
                result["benchmark"]["status"]
            )

        elif cid == "AUDIT-001":
            actual += " Verification result: " + str(
                result["verification"]["verified"]
            )

        elif cid == "QUALITY-001":
            actual += " Recorded stages passed: " + str(
                result["quality_report"]["stages_passed"]
            )

        output["comparisons"].append({
            "control_id": cid,
            "title": control["name"],
            "expected": expectations[cid],
            "actual": actual,
            "status": control["status"],
            "corrective_action": control.get("corrective_action"),
            "references": references.get(cid, []),
            "requirement_review_status": "PENDING",
            "formal_clause_assessment": "NOT_PERFORMED",
        })

    output["status"] = "TECHNICAL_COMPARISON_AVAILABLE"

    if workflow == "greenwashing_claim_analysis":
        output["frameworks"] = [{
            "framework": "GHG Protocol",
            "assessment_type": "SUPPORTING_TECHNICAL_COMPARISON",
            "formal_conformance": "NOT_DETERMINED",
        }]

    output["limitations"] = [
        "These are supporting technical controls, not formal legal requirements.",
        "Recorded assessment results do not establish independent assurance.",
        "No new ledger transaction or external submission was performed.",
        "Human review remains required.",
    ]

    output["comparison_sha256"] = fingerprint(output)

    return output


def build_evidence_comparison(result, assessment):
    workflow = result["workflow"]

    if assessment["workflow"] != workflow:
        raise ValueError("Assessment workflow mismatch")

    result_digest = fingerprint(result)

    output = {
        "comparison_version": COMPARISON_VERSION,
        "workflow": workflow,
        "result_sha256": result_digest,
        "status": "NOT_ASSESSED",
        "frameworks": [],
        "metrics": [],
        "comparisons": [],
        "legal_compliance": "NOT_DETERMINED",
        "independent_assurance": "NOT_GRANTED",
        "human_review_required": True,
    }

    if workflow == "regulatory_readiness_review":
        from app.services.intelligence.regulatory_comparison import (
            build_regulatory_comparison,
        )

        return build_regulatory_comparison(
            result, assessment, output
        )

    if workflow == "scope3_freight_estimation":
        from app.services.intelligence.freight_comparison import (
            build_freight_comparison,
        )

        return build_freight_comparison(
            result, assessment, output
        )

    if workflow in ADDITIONAL_EXPECTATIONS:
        return build_additional_comparison(
            result, assessment, output
        )

    if workflow not in ENERGY_WORKFLOWS:
        output["comparison_sha256"] = fingerprint(output)
        return output

    facts = assessment["facts"]

    calculated = Decimal(facts["recomputed_tco2e"])
    recorded = Decimal(facts["calculated_tco2e"])
    reported = Decimal(facts["reported_tco2e"])

    if not all(
        value.is_finite() and value >= 0
        for value in (calculated, recorded, reported)
    ):
        raise ValueError("Invalid emissions comparison")

    with localcontext() as context:
        context.prec = 64
        difference = calculated - reported

        percentage = (
            format(
                difference / calculated * Decimal("100"),
                ".6f",
            )
            if calculated > 0
            else None
        )

    calculation_valid = calculated == recorded

    finding = (
        "CALCULATION_INCONSISTENCY"
        if not calculation_valid
        else "UNDERSTATEMENT" if difference > 0
        else "OVERSTATEMENT" if difference < 0
        else "CONSISTENT"
    )

    output["status"] = "TECHNICAL_COMPARISON_AVAILABLE"

    output["frameworks"] = [{
        "framework": "GHG Protocol",
        "scope": assessment["scope"],
        "assessment_type": "SUPPORTING_TECHNICAL_COMPARISON",
        "formal_conformance": "NOT_DETERMINED",
    }]

    output["metrics"] = [
        {
            "id": "calculated_emissions",
            "label": "Recalculated emissions",
            "value": format(calculated, "f"),
            "unit": "tCO2e",
        },
        {
            "id": "reported_emissions",
            "label": "Reported emissions",
            "value": format(reported, "f"),
            "unit": "tCO2e",
        },
        {
            "id": "emissions_difference",
            "label": "Recalculated minus reported",
            "value": format(difference, "f"),
            "unit": "tCO2e",
        },
        {
            "id": "percentage_difference",
            "label": "Difference relative to recalculated emissions",
            "value": percentage,
            "unit": "%",
        },
    ]

    expectations = {
        "ENERGY-001": (
            "Activity quantities and emission factors should "
            "be available for calculation."
        ),
        "ENERGY-002": (
            "Recorded emissions should agree with an independent "
            "recalculation using the supplied inputs."
        ),
        "ENERGY-003": (
            "Reported emissions should reconcile with the "
            "validated calculation."
        ),
        "ENERGY-004": (
            "Emission factors should have documented sources, "
            "versions and applicability."
        ),
        "ENERGY-005": (
            "Activity data should be supported by authentic "
            "source documentation."
        ),
        "ENERGY-006": (
            "Inventory completeness requires evidence covering "
            "the applicable reporting boundary and period."
        ),
        "ENERGY-007": (
            "The applicable Scope 2 accounting method should "
            "be documented."
            if assessment["scope"] == 2
            else "Organizational and operational boundaries "
                 "should be documented."
        ),
    }

    mapping = assessment["requirement_mapping"]

    if mapping["result_sha256"] != result_digest:
        raise ValueError("Requirement mapping digest mismatch")

    mappings = {
        item["control_id"]: item
        for item in mapping["mappings"]
    }

    for control in assessment["controls"]:
        control_id = control["control_id"]

        if control_id not in expectations:
            continue

        actual = control["detail"]

        if control_id == "ENERGY-001":
            actual = (
                f"Activity: {facts['quantity_kwh']} kWh. "
                f"Factor: {facts['factor_kg_co2e_per_kwh']} "
                "kgCO2e/kWh."
            )

        elif control_id == "ENERGY-002":
            actual = (
                f"Recalculated: {calculated:f} tCO2e. "
                f"Recorded calculation: {recorded:f} tCO2e."
            )

        elif control_id == "ENERGY-003":
            actual = (
                f"Recalculated: {calculated:f} tCO2e. "
                f"Reported: {reported:f} tCO2e. "
                f"Difference: {difference:f} tCO2e. "
                f"Finding: {finding}."
            )

            if percentage is not None:
                actual += f" Relative difference: {percentage}%."

        output["comparisons"].append({
            "control_id": control_id,
            "title": control["name"],
            "expected": expectations[control_id],
            "actual": actual,
            "status": control["status"],
            "corrective_action": control.get(
                "corrective_action"
            ),
            "references": mappings.get(
                control_id, {}
            ).get("references", []),
            "requirement_review_status": "PENDING",
            "formal_clause_assessment": "NOT_PERFORMED",
        })

    output["finding"] = finding
    output["calculation_valid"] = calculation_valid

    output["limitations"] = [
        "Expected conditions are supporting technical controls.",
        "Candidate references require formal source review.",
        "Supplied emission factors are not independently verified.",
        "A single activity record does not establish inventory completeness.",
    ]

    output["comparison_sha256"] = fingerprint(output)

    return output
