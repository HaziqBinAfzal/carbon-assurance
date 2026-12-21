"""Evidence-specific supporting technical assessment.

Single-record verification must not be represented
as complete inventory or regulatory certification.
"""

from decimal import Decimal, localcontext

from app.services.intelligence.grounded_analysis import (
    energy_context,
    ENERGY_WORKFLOWS,
    decimal_value,
)

from app.services.intelligence.standards_context import (
    build_standards_context,
)

from app.services.compliance.calculation import (
    calculate_emissions,
)

ASSESSMENT_VERSION = "veridian-evidence-assessment-v1"


def assess_energy_evidence(result):
    facts = energy_context(result)
    standards = build_standards_context(
        result["workflow"]
    )

    expected_scope = (
        2 if result["workflow"] ==
        "scope2_electricity_verification"
        else 1
    )

    if type(result.get("scope")) is not int:
        raise ValueError("Invalid scope")

    if result["scope"] != expected_scope:
        raise ValueError("Workflow scope mismatch")

    quantity = decimal_value(
        result["quantity_kwh"]
    )

    factor = decimal_value(
        result["factor_kg_co2e_per_kwh"]
    )

    if quantity < 0 or factor < 0:
        raise ValueError("Invalid activity values")

    calculated = decimal_value(
        facts["calculated_tco2e"]
    )

    reported = decimal_value(
        facts["reported_tco2e"]
    )

    difference = decimal_value(
        facts["difference_tco2e"]
    )

    with localcontext() as context:
        context.prec = 64

        recomputed = calculate_emissions(
            quantity, factor
        )

        percentage = (
            format(
                difference / calculated * Decimal("100"),
                ".6f",
            )
            if calculated > 0
            else None
        )

    references = [
        item["source_id"]
        for item in standards["references"]
    ]

    controls = []

    def add(control_id, name, status, detail,
            corrective_action=None, source_ids=()):
        controls.append({
            "control_id": control_id,
            "name": name,
            "status": status,
            "detail": detail,
            "corrective_action": corrective_action,
            "reference_ids": [
                source for source in source_ids
                if source in references
            ],
            "mapping_type": "SUPPORTING_TECHNICAL_CONTROL",
        })

    add(
        "ENERGY-001",
        "Activity evidence availability",
        "PASSED",
        "The verified result contains activity and factor values.",
        source_ids=("GHG-CORPORATE", "GHG-SCOPE2"),
    )

    calculation_valid = recomputed == calculated

    add(
        "ENERGY-002",
        "Emissions calculation accuracy",
        "PASSED" if calculation_valid else "FAILED",
        "Activity emissions recalculated from supplied values.",
        None if calculation_valid
        else "Investigate the inconsistent calculation.",
        source_ids=(
            "GHG-CORPORATE",
            "GHG-SCOPE2",
        ),
    )

    add(
        "ENERGY-003",
        "Reported emissions reconciliation",
        (
            "REVIEW_REQUIRED" if not calculation_valid
            else "PASSED" if difference == 0
            else "FAILED"
        ),
        "Reported emissions compared with the calculated value.",
        (
            "Resolve calculation inconsistency first."
            if not calculation_valid
            else None if difference == 0
            else "Reconcile and correct the reported emissions."
        ),
        source_ids=("GHG-CORPORATE",),
    )

    add(
        "ENERGY-004",
        "Emission factor provenance",
        "REVIEW_REQUIRED",
        "The emission factor was supplied by the user.",
        "Provide the factor source, version and applicability.",
        source_ids=(
            "GHG-CORPORATE",
            "GHG-SCOPE2",
        ),
    )

    add(
        "ENERGY-005",
        "Source authenticity",
        "MISSING_EVIDENCE",
        "CSV integrity does not establish source authenticity.",
        "Provide supporting invoices or meter records.",
        source_ids=("GHG-CORPORATE", "GHG-SCOPE2"),
    )

    add(
        "ENERGY-006",
        "Complete inventory reconciliation",
        "NOT_ASSESSED",
        "A single activity record is not a complete inventory.",
        "Provide a complete reporting-period inventory.",
        source_ids=("GHG-CORPORATE",),
    )

    if expected_scope == 2:
        add(
            "ENERGY-007",
            "Scope 2 accounting method",
            "REVIEW_REQUIRED",
            "Location-based or market-based method is not established.",
            "Identify the accounting method and supporting evidence.",
            source_ids=("GHG-SCOPE2",),
        )
    else:
        add(
            "ENERGY-007",
            "Organizational boundary",
            "REVIEW_REQUIRED",
            "Organizational control has not been independently established.",
            "Provide organizational boundary documentation.",
            source_ids=("GHG-CORPORATE",),
        )

    counts = {}

    for control in controls:
        status = control["status"]
        counts[status] = counts.get(status, 0) + 1

    return {
        "assessment_version": ASSESSMENT_VERSION,
        "workflow": result["workflow"],
        "scope": expected_scope,
        "assessment_scope": "single_activity_record",
        "facts": {
            **facts,
            "quantity_kwh": format(quantity, "f"),
            "factor_kg_co2e_per_kwh": format(factor, "f"),
            "recomputed_tco2e": format(recomputed, "f"),
            "difference_percent_of_calculated": percentage,
        },
        "status": (
            "TECHNICAL_GAPS_IDENTIFIED"
            if counts.get("FAILED")
            else "ADDITIONAL_EVIDENCE_REQUIRED"
        ),
        "controls": controls,
        "counts": counts,
        "standards_context": standards,
        "standards_clause_assessment": "NOT_PERFORMED",
        "mandatory_applicability": "NOT_DETERMINED",
        "legal_compliance": "NOT_DETERMINED",
        "independent_assurance": "NOT_GRANTED",
        "human_review_required": True,
    }



SPECIALIZED_WORKFLOWS = frozenset({
    "evidence_assurance_review",
    "software_quality_review",
    "regulatory_readiness_review",
})


def assess_specialized_evidence(result):
    workflow = result["workflow"]
    standards = build_standards_context(workflow)
    controls = []

    def add(control_id, name, status, detail, action=None):
        controls.append({
            "control_id": control_id,
            "name": name,
            "status": status,
            "detail": detail,
            "corrective_action": action,
            "reference_ids": [],
            "mapping_type": "SUPPORTING_TECHNICAL_CONTROL",
        })

    if workflow == "evidence_assurance_review":
        verified = result["verification"]["verified"]

        if type(verified) is not bool:
            raise ValueError("Invalid integrity result")

        add(
            "AUDIT-001",
            "Cryptographic evidence integrity",
            "PASSED" if verified else "FAILED",
            "Recorded evidence package verification result.",
            None if verified else "Investigate package integrity.",
        )

        add(
            "AUDIT-002",
            "Source authenticity",
            "MISSING_EVIDENCE",
            "Cryptographic integrity does not establish authenticity.",
            "Review original supporting evidence.",
        )

        add(
            "AUDIT-003",
            "Independent assurance",
            "REVIEW_REQUIRED",
            "Independent third-party assurance has not been granted.",
            "Obtain independent auditor review.",
        )

    elif workflow == "software_quality_review":
        report = result["quality_report"]

        historical_pass = (
            result["status"] == "historical_gate_passed"
            and report["status"] == "passed"
            and report["stages_passed"] == 9
        )

        add(
            "QUALITY-001",
            "Historical quality gate",
            "PASSED" if historical_pass else "FAILED",
            "Assessment of the recorded historical quality report.",
        )

        add(
            "QUALITY-002",
            "Current build verification",
            "NOT_ASSESSED",
            "Tests were not rerun by this workflow.",
            "Run the complete current-build quality gate.",
        )

        add(
            "QUALITY-003",
            "Quality report signature",
            "REVIEW_REQUIRED",
            "Report signature has not been verified.",
            "Establish trusted report provenance.",
        )

    elif workflow == "regulatory_readiness_review":
        assessment = result["assessment"]
        valid = assessment["snapshot_integrity_valid"]

        if type(valid) is not bool:
            raise ValueError("Invalid snapshot integrity result")

        add(
            "REG-001",
            "Reporting snapshot integrity",
            "PASSED" if valid else "FAILED",
            "Recorded reporting snapshot integrity assessment.",
            None if valid else "Investigate snapshot integrity.",
        )

        add(
            "REG-002",
            "Disclosure readiness",
            "REVIEW_REQUIRED" if valid else "NOT_ASSESSED",
            "Existing disclosure assessment requires human review.",
            "Review the recorded evidence requirements and gaps.",
        )

        add(
            "REG-003",
            "Current regulatory status",
            "NOT_ASSESSED",
            "Live regulatory status has not been verified.",
            "Review current official regulatory publications.",
        )

        add(
            "REG-004",
            "Legal applicability",
            "REVIEW_REQUIRED",
            "Mandatory applicability has not been determined.",
            "Obtain jurisdiction-specific applicability review.",
        )

    else:
        raise ValueError("Unsupported specialized workflow")

    counts = {}

    for control in controls:
        status = control["status"]
        counts[status] = counts.get(status, 0) + 1

    return {
        "assessment_version": ASSESSMENT_VERSION,
        "workflow": workflow,
        "assessment_scope": "workflow_specific",
        "status": (
            "TECHNICAL_GAPS_IDENTIFIED"
            if counts.get("FAILED")
            else "ADDITIONAL_EVIDENCE_REQUIRED"
        ),
        "controls": controls,
        "counts": counts,
        "standards_context": standards,
        "standards_clause_assessment": "NOT_PERFORMED",
        "mandatory_applicability": "NOT_DETERMINED",
        "legal_compliance": "NOT_DETERMINED",
        "independent_assurance": "NOT_GRANTED",
        "human_review_required": True,
    }



ADVANCED_WORKFLOWS = frozenset({
    "scope3_freight_estimation",
    "carbon_credit_inspection",
    "greenwashing_claim_analysis",
})


def assess_advanced_evidence(result):
    workflow = result["workflow"]
    standards = build_standards_context(workflow)
    controls = []
    facts = {}

    references = {
        item["source_id"]
        for item in standards["references"]
    }

    def add(control_id, name, status, detail,
            action=None, source_ids=()):
        controls.append({
            "control_id": control_id,
            "name": name,
            "status": status,
            "detail": detail,
            "corrective_action": action,
            "reference_ids": [
                item for item in source_ids
                if item in references
            ],
            "mapping_type": "SUPPORTING_TECHNICAL_CONTROL",
        })

    if workflow == "scope3_freight_estimation":
        estimated = decimal_value(
            result["estimated_tco2e"]
        )

        baseline = decimal_value(
            result["baseline_tco2e"]
        )

        interval = result["prediction_interval"]

        lower = decimal_value(
            interval["lower_tco2e"]
        )

        upper = decimal_value(
            interval["upper_tco2e"]
        )

        if min(estimated, baseline, lower, upper) < 0:
            raise ValueError("Negative freight emissions")

        valid_interval = lower <= estimated <= upper

        facts = {
            "estimated_tco2e": str(estimated),
            "baseline_tco2e": str(baseline),
            "lower_tco2e": str(lower),
            "upper_tco2e": str(upper),
            "emissions_type": "model_estimated",
        }

        add(
            "FREIGHT-001",
            "Freight estimation",
            "PASSED" if result["status"] ==
            "estimate_generated" else "FAILED",
            "Recorded model-generated emissions estimate.",
            source_ids=("GHG-SCOPE3",),
        )

        add(
            "FREIGHT-002",
            "Prediction interval consistency",
            "PASSED" if valid_interval else "FAILED",
            "Estimate checked against recorded interval.",
            None if valid_interval
            else "Investigate the prediction interval.",
        )

        add(
            "FREIGHT-003",
            "Real-world model validation",
            "REVIEW_REQUIRED",
            "Training data is synthetic; real-world accuracy "
            "and interval coverage are not established.",
            "Validate using independently measured freight data.",
        )

        add(
            "FREIGHT-004",
            "Baseline factor provenance",
            "REVIEW_REQUIRED",
            "Illustrative baseline is not ground truth.",
            "Obtain applicable freight emission factors.",
            source_ids=("GHG-SCOPE3",),
        )

        add(
            "FREIGHT-005",
            "Scope 3 classification",
            "REVIEW_REQUIRED",
            "Scope 3 classification is not independently verified.",
            "Confirm value-chain category and reporting boundary.",
            source_ids=("GHG-SCOPE3",),
        )

        add(
            "FREIGHT-006",
            "Source authenticity",
            "MISSING_EVIDENCE",
            "Shipment source authenticity is not verified.",
            "Obtain supporting shipment records.",
        )

    elif workflow == "carbon_credit_inspection":
        peer_match = result["peer_consistency"] == "matched"

        allocation = result.get("allocation")

        reconciliation = result[
            "test_registry_reconciliation"
        ]

        conflicts = reconciliation["conflict_count"]

        if type(conflicts) is not int or conflicts < 0:
            raise ValueError("Invalid registry conflict count")

        inspection = [
            event for event in result["execution_trace"]
            if event["stage"] == "ledger_inspection"
        ]

        integrity_passed = (
            len(inspection) == 1
            and inspection[0]["status"] == "passed"
            and peer_match
        )

        facts = {
            "peer_consistency": result["peer_consistency"],
            "allocation_available": allocation is not None,
            "test_registry_conflicts": conflicts,
            "simulated": True,
        }

        add(
            "LEDGER-001",
            "Fabric peer consistency",
            "PASSED" if peer_match else "FAILED",
            "Comparison of recorded Fabric peer responses.",
            None if peer_match
            else "Investigate inconsistent ledger responses.",
        )

        add(
            "LEDGER-002",
            "Lifecycle and origin inspection",
            "PASSED" if integrity_passed else "REVIEW_REQUIRED",
            "Recorded ledger inspection outcome.",
        )

        allocation_passed = (
            allocation is not None
            and result.get("verification_status")
            == "allocation_reconciled"
            and any(
                event["stage"] == "allocation_reconciliation"
                and event["status"] == "passed"
                for event in result["execution_trace"]
            )
        )

        add(
            "LEDGER-003",
            "Internal allocation reconciliation",
            "PASSED" if allocation_passed else "REVIEW_REQUIRED",
            "Internal allocation reconciliation status.",
            None if allocation_passed
            else "Review the credit verification policy.",
        )

        add(
            "LEDGER-004",
            "Test registry reconciliation",
            "FAILED" if conflicts else "PASSED",
            f"Test registry conflicts recorded: {conflicts}.",
            "Investigate simulated registry conflicts."
            if conflicts else None,
        )

        add(
            "LEDGER-005",
            "External double counting",
            "NOT_ASSESSED",
            "Test registries do not establish external uniqueness.",
            "Reconcile against authoritative external registries.",
        )

        add(
            "LEDGER-006",
            "External certification",
            "REVIEW_REQUIRED",
            "Simulated credits are not externally certified.",
            "Obtain independent registry and certification evidence.",
        )

    elif workflow == "greenwashing_claim_analysis":
        claims = result["claims"]
        contradictions = result["contradictions"]

        if not isinstance(claims, list):
            raise ValueError("Invalid claim collection")

        if type(contradictions) is not int:
            raise ValueError("Invalid contradiction count")

        actual = sum(
            item["status"] == "contradicted"
            for item in claims
        )

        if contradictions != actual:
            raise ValueError("Claim contradiction count mismatch")

        facts = {
            "claim_count": len(claims),
            "contradictions": contradictions,
            "ml_assessment_count": len(
                result["ml_assessments"]
            ),
            "benchmark_status": result["benchmark"]["status"],
            "fraud_determination": False,
        }

        add(
            "CLAIM-001",
            "Claim extraction",
            "PASSED" if claims else "MISSING_EVIDENCE",
            f"Extracted claims: {len(claims)}.",
            None if claims
            else "Provide a measurable sustainability claim.",
        )

        consistent = (
            bool(claims)
            and all(
                item["status"] == "numerically_consistent"
                for item in claims
            )
        )

        add(
            "CLAIM-002",
            "Claim evidence comparison",
            "FAILED" if contradictions
            else "PASSED" if consistent
            else "REVIEW_REQUIRED",
            f"Numerical contradictions: {contradictions}.",
            "Reconcile claims against supporting records."
            if not consistent else None,
            source_ids=("GHG-CORPORATE",),
        )

        add(
            "CLAIM-003",
            "ML inconsistency detection",
            "REVIEW_REQUIRED",
            "ML assessment uses synthetic training data.",
            "Validate findings against independently reviewed data.",
        )

        add(
            "CLAIM-004",
            "Industry benchmarking",
            "REVIEW_REQUIRED",
            "Synthetic peer data is not authoritative industry evidence.",
            "Obtain representative published benchmark data.",
        )

        add(
            "CLAIM-005",
            "Fraud determination",
            "NOT_ASSESSED",
            "Numerical contradictions do not establish fraud.",
            "Refer material discrepancies for human investigation.",
        )

    else:
        raise ValueError("Unsupported advanced workflow")

    counts = {}

    for control in controls:
        status = control["status"]
        counts[status] = counts.get(status, 0) + 1

    return {
        "assessment_version": ASSESSMENT_VERSION,
        "workflow": workflow,
        "assessment_scope": "workflow_specific",
        "status": (
            "TECHNICAL_GAPS_IDENTIFIED"
            if counts.get("FAILED")
            else "ADDITIONAL_EVIDENCE_REQUIRED"
        ),
        "facts": facts,
        "controls": controls,
        "counts": counts,
        "standards_context": standards,
        "standards_clause_assessment": "NOT_PERFORMED",
        "mandatory_applicability": "NOT_DETERMINED",
        "legal_compliance": "NOT_DETERMINED",
        "independent_assurance": "NOT_GRANTED",
        "human_review_required": True,
    }


def _assess_verified_result_base(result):
    if result.get("workflow") in ADVANCED_WORKFLOWS:
        return assess_advanced_evidence(result)

    if result.get("workflow") in SPECIALIZED_WORKFLOWS:
        return assess_specialized_evidence(result)

    if result.get("workflow") in ENERGY_WORKFLOWS:
        return assess_energy_evidence(result)

    return {
        "assessment_version": ASSESSMENT_VERSION,
        "workflow": result["workflow"],
        "status": "ASSESSMENT_ADAPTER_PENDING",
        "standards_context": build_standards_context(
            result["workflow"]
        ),
        "controls": [],
        "counts": {},
        "standards_clause_assessment": "NOT_PERFORMED",
        "legal_compliance": "NOT_DETERMINED",
        "independent_assurance": "NOT_GRANTED",
        "human_review_required": True,
    }


def assess_verified_result(result):
    """Assess technical evidence and attach traceable mappings."""

    from app.services.intelligence.requirement_mapping import (
        build_requirement_mapping,
    )

    assessment = _assess_verified_result_base(result)

    assessment["requirement_mapping"] = (
        build_requirement_mapping(result, assessment)
    )

    from app.services.intelligence.evidence_comparison import (
        build_evidence_comparison,
    )

    assessment["evidence_comparison"] = (
        build_evidence_comparison(result, assessment)
    )

    return assessment
