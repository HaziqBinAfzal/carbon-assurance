from decimal import Decimal
import hashlib

import pytest

from app.services.intelligence.evidence_ingestion import (
    EvidenceValidationError,
    verify_electricity_csv,
    verify_natural_gas_csv,
)


HEADER = (
    "facility,period,activity_type,quantity,unit,"
    "factor_kg_co2e_per_unit,reported_tco2e\n"
)


def evidence(
    quantity="5000",
    factor="0.20",
    reported="0.80",
    activity="natural_gas",
    unit="kWh",
    period="2026-03",
):
    return (
        HEADER
        + f"Site A,{period},{activity},"
        + f"{quantity},{unit},{factor},{reported}\n"
    ).encode()


def test_scope1_calculation():
    result = verify_natural_gas_csv(evidence())

    assert result["scope"] == 1
    assert result["workflow"] == (
        "scope1_natural_gas_verification"
    )

    assert Decimal(result["calculated_tco2e"]) == Decimal("1")
    assert Decimal(result["reported_tco2e"]) == Decimal("0.8")
    assert Decimal(result["difference_tco2e"]) == Decimal("0.2")

    assert Decimal(
        result["difference_percent_of_calculated"]
    ) == Decimal("20")

    assert result["finding"] == "understatement"
    assert result["status"] == "discrepancy_detected"


def test_consistent_claim():
    result = verify_natural_gas_csv(
        evidence(reported="1.00")
    )

    assert result["finding"] == "consistent"
    assert result["status"] == "consistent"


def test_overstatement():
    result = verify_natural_gas_csv(
        evidence(reported="1.20")
    )

    assert result["finding"] == "overstatement"

    assert Decimal(
        result["difference_tco2e"]
    ) == Decimal("-0.20")


def test_zero_emissions():
    result = verify_natural_gas_csv(
        evidence(quantity="0", reported="0")
    )

    assert Decimal(result["calculated_tco2e"]) == 0

    assert result[
        "difference_percent_of_calculated"
    ] is None


def test_evidence_integrity():
    raw = evidence()
    result = verify_natural_gas_csv(raw)

    assert result["evidence_sha256"] == (
        hashlib.sha256(raw).hexdigest()
    )


def test_assurance_boundaries():
    result = verify_natural_gas_csv(evidence())

    assert result["factor_status"] == (
        "user_supplied_unverified"
    )

    assert result["independent_assurance"] == "not_granted"
    assert result["regulatory_compliance"] == "not_determined"

    assert result["organizational_boundary_verified"] is False
    assert result["credit_deductions_applied"] is False


def test_execution_trace():
    result = verify_natural_gas_csv(evidence())

    trace = result["execution_trace"]

    assert len(trace) == 5

    assert [event["stage"] for event in trace] == [
        "evidence_integrity",
        "schema_validation",
        "emissions_calculation",
        "claim_comparison",
        "assurance_review",
    ]

    assert trace[1]["result"]["scope"] == 1
    assert trace[3]["status"] == "flagged"
    assert trace[4]["status"] == "pending"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"activity": "electricity"},
        {"activity": "diesel"},
        {"unit": "litres"},
        {"unit": "m3"},
        {"quantity": "-5000"},
        {"quantity": "NaN"},
        {"quantity": "Infinity"},
        {"factor": "-0.20"},
        {"factor": "NaN"},
        {"reported": "-1"},
        {"period": "2026-13"},
    ],
)
def test_invalid_evidence_rejected(kwargs):
    with pytest.raises(EvidenceValidationError):
        verify_natural_gas_csv(evidence(**kwargs))


def test_multiple_rows_rejected():
    raw = evidence()

    raw += (
        b"Site B,2026-03,natural_gas,"
        b"5000,kWh,0.20,0.80\n"
    )

    with pytest.raises(EvidenceValidationError):
        verify_natural_gas_csv(raw)


def test_cross_workflow_rejection():
    with pytest.raises(EvidenceValidationError):
        verify_electricity_csv(evidence())


def test_scope2_regression():
    result = verify_electricity_csv(
        evidence(
            activity="electricity",
            quantity="10000",
            factor="0.40",
            reported="3.00",
        )
    )

    assert result["scope"] == 2
    assert Decimal(result["calculated_tco2e"]) == Decimal("4")
    assert result["finding"] == "understatement"

    assert result["workflow"] == (
        "scope2_electricity_verification"
    )

    assert "organizational_boundary" not in result
