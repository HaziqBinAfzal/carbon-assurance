"""Scope 3 freight evidence comparison."""

from decimal import Decimal, localcontext

from app.services.intelligence.requirement_mapping import fingerprint


EXPECTATIONS = {
    "FREIGHT-001": (
        "Freight emissions estimates should use a documented "
        "calculation or estimation methodology."
    ),
    "FREIGHT-002": (
        "The estimate should be internally consistent with "
        "its recorded prediction interval."
    ),
    "FREIGHT-003": (
        "Model accuracy and uncertainty should be evaluated "
        "against representative real-world evidence."
    ),
    "FREIGHT-004": (
        "Baseline emission factors should have documented "
        "sources, versions and applicability."
    ),
    "FREIGHT-005": (
        "Freight activities should be assigned to the appropriate "
        "Scope 3 category and reporting boundary."
    ),
    "FREIGHT-006": (
        "Shipment activity data should be supported by "
        "authentic source records."
    ),
}


def build_freight_comparison(result, assessment, output):
    facts = assessment["facts"]

    estimated = Decimal(facts["estimated_tco2e"])
    baseline = Decimal(facts["baseline_tco2e"])
    lower = Decimal(facts["lower_tco2e"])
    upper = Decimal(facts["upper_tco2e"])

    values = (estimated, baseline, lower, upper)

    if not all(v.is_finite() and v >= 0 for v in values):
        raise ValueError("Invalid freight comparison values")

    with localcontext() as context:
        context.prec = 64

        difference = estimated - baseline

        percentage = (
            format(difference / baseline * 100, ".6f")
            if baseline > 0 else None
        )

        width = upper - lower

    valid_interval = lower <= estimated <= upper

    output["status"] = "TECHNICAL_COMPARISON_AVAILABLE"

    output["frameworks"] = [{
        "framework": "GHG Protocol",
        "scope": 3,
        "assessment_type": "MODEL_ESTIMATION_REVIEW",
        "formal_conformance": "NOT_DETERMINED",
    }]

    output["finding"] = (
        "INTERVAL_CONSISTENT"
        if valid_interval
        else "INTERVAL_INCONSISTENT"
    )

    output["interval_valid"] = valid_interval
    output["emissions_type"] = "model_estimated"

    metrics = [
        ("estimated_emissions", "Model estimate", estimated),
        ("baseline_emissions", "Illustrative baseline", baseline),
        ("lower_bound", "Recorded lower bound", lower),
        ("upper_bound", "Recorded upper bound", upper),
        ("interval_width", "Recorded interval width", width),
        ("baseline_difference", "Estimate minus baseline", difference),
    ]

    output["metrics"] = [
        {
            "id": key,
            "label": label,
            "value": format(value, "f"),
            "unit": "tCO2e",
        }
        for key, label, value in metrics
    ]

    output["metrics"].append({
        "id": "baseline_percentage_difference",
        "label": "Difference relative to illustrative baseline",
        "value": percentage,
        "unit": "%",
    })

    mapping = assessment["requirement_mapping"]

    if mapping["result_sha256"] != fingerprint(result):
        raise ValueError("Requirement mapping digest mismatch")

    mappings = {
        item["control_id"]: item
        for item in mapping["mappings"]
    }

    for control in assessment["controls"]:
        cid = control["control_id"]

        if cid not in EXPECTATIONS:
            continue

        actual = control["detail"]

        if cid == "FREIGHT-001":
            actual = (
                f"Model estimate: {estimated:f} tCO2e. "
                "This is an estimate, not a measurement."
            )

        elif cid == "FREIGHT-002":
            actual = (
                f"Estimate: {estimated:f} tCO2e. "
                f"Recorded interval: {lower:f} to {upper:f} "
                f"tCO2e. Internal consistency: {valid_interval}."
            )

        elif cid == "FREIGHT-004":
            actual = (
                f"Illustrative baseline: {baseline:f} tCO2e. "
                f"Estimate minus baseline: {difference:f} tCO2e. "
                "The baseline is not independently verified."
            )

        output["comparisons"].append({
            "control_id": cid,
            "title": control["name"],
            "expected": EXPECTATIONS[cid],
            "actual": actual,
            "status": control["status"],
            "corrective_action": control.get("corrective_action"),
            "references": mappings.get(cid, {}).get("references", []),
            "requirement_review_status": "PENDING",
            "formal_clause_assessment": "NOT_PERFORMED",
        })

    output["limitations"] = [
        "Model training data is synthetic.",
        "The illustrative baseline is not ground truth.",
        "Interval consistency does not establish statistical coverage.",
        "Freight estimation does not establish complete Scope 3 accounting.",
        "Formal standards conformance has not been determined.",
    ]

    output["comparison_sha256"] = fingerprint(output)

    return output
