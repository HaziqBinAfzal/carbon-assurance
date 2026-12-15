"""Shared ESG evidence verification controls."""

from decimal import Decimal, DecimalException

CONTROL_VERSION = "veridian-controls-v2"

CONTROLS = (
    ("ESG-001", "Activity evidence availability"),
    ("ESG-002", "Unique activity records"),
    ("ESG-003", "Emissions calculation accuracy"),
    ("ESG-004", "Inventory reconciliation"),
    ("ESG-005", "Gross emissions without credit deductions"),
)

from app.services.compliance.calculation import (
    TOLERANCE, number, calculate_emissions,
)


def evaluate_controls(evidence):
    evidence = evidence if isinstance(evidence, dict) else {}
    records = evidence.get("activity_records", [])
    emissions = evidence.get("emissions", {})
    if not isinstance(emissions, dict):
        emissions = {}
    results = []

    def add(index, status, detail, action):
        control_id, name = CONTROLS[index]
        results.append({
            "control_id": control_id,
            "name": name,
            "status": status,
            "detail": detail,
            "corrective_action": action,
            "control_version": CONTROL_VERSION,
        })

    if not isinstance(records, list) or not records:
        for index in range(5):
            add(
                index, "MISSING_EVIDENCE",
                "No usable activity records.",
                "Provide a complete evidence snapshot.",
            )
        return results

    add(0, "PASSED", "Activity records available.", None)

    try:
        ids = [record["id"] for record in records]
        unique = (
            all(isinstance(i, str) and i.strip() for i in ids)
            and len(ids) == len(set(ids))
        )
    except (KeyError, TypeError):
        unique = False

    add(
        1,
        "PASSED" if unique else "FAILED",
        "Activity identifiers checked.",
        None if unique else "Correct duplicate or invalid identifiers.",
    )

    totals = {scope: Decimal("0") for scope in (1, 2, 3)}
    valid = True
    observed_scopes = set()
    reconciled = False

    for record in records:
        try:
            scope = record["scope"]
            if type(scope) is not int or scope not in totals:
                raise ValueError("Invalid scope")

            calculated = calculate_emissions(
                record["quantity"],
                record["kg_co2e_per_unit"],
            )

            if abs(
                calculated - number(record["emissions_tco2e"])
            ) > TOLERANCE:
                valid = False

            totals[scope] += calculated
            observed_scopes.add(scope)

        except (KeyError, TypeError, ValueError, DecimalException):
            valid = False

    add(
        2,
        "PASSED" if valid else "FAILED",
        "Activity emissions independently recalculated.",
        None if valid else "Correct invalid activity or emissions values.",
    )

    if not valid or not unique:
        add(
            3, "REVIEW_REQUIRED",
            "Upstream activity controls failed.",
            "Resolve activity findings before reconciliation.",
        )
    else:
        try:
            reconciled = all(
                abs(
                    totals[scope]
                    - number(emissions[f"scope{scope}_tco2e"])
                ) <= TOLERANCE
                for scope in totals
            ) and emissions.get("missing_scopes") == sorted(
                set(totals) - observed_scopes
            ) and abs(
                sum(totals.values())
                - number(emissions["known_total_tco2e"])
            ) <= TOLERANCE
        except (KeyError, TypeError, ValueError, DecimalException):
            reconciled = False

        add(
            3,
            "PASSED" if reconciled else "FAILED",
            "Scope totals and gross inventory checked.",
            None if reconciled else "Reconcile captured inventory totals.",
        )

    deduction = emissions.get("credit_deductions_applied")

    status = (
        "PASSED" if deduction is False and reconciled
        else "REVIEW_REQUIRED" if deduction is False
        else "FAILED" if deduction is True
        else "MISSING_EVIDENCE"
    )

    add(
        4, status,
        "Recorded carbon credit deduction indicator checked.",
        None if status == "PASSED"
        else "Provide gross emissions without credit deductions.",
    )

    return results
