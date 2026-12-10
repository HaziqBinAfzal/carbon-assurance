import hashlib

from decimal import Decimal

import pytest

from app.services.intelligence.evidence_ingestion import (
    EvidenceValidationError,
    verify_electricity_csv,
)


HEADER = (
    "facility,period,activity_type,quantity,unit,"
    "factor_kg_co2e_per_unit,reported_tco2e\n"
)


def evidence(
    quantity="10000",
    factor="0.40",
    reported="3.00",
    unit="kWh",
    period="2026-03",
    activity="electricity",
):
    return (
        HEADER
        + f"Site A,{period},{activity},"
          f"{quantity},{unit},{factor},{reported}\n"
    ).encode()


def test_understatement():
    raw = evidence()
    result = verify_electricity_csv(raw)

    assert result["status"] == "discrepancy_detected"
    assert Decimal(result["calculated_tco2e"]) == 4
    assert Decimal(result["difference_tco2e"]) == 1

    assert Decimal(
        result["difference_percent_of_calculated"]
    ) == 25

    assert result["finding"] == "understatement"

    assert result["evidence_sha256"] == (
        hashlib.sha256(raw).hexdigest()
    )


def test_consistent_claim():
    result = verify_electricity_csv(
        evidence(reported="4.00")
    )

    assert result["status"] == "consistent"
    assert result["finding"] == "consistent"


def test_overstatement():
    result = verify_electricity_csv(
        evidence(reported="5.00")
    )

    assert result["finding"] == "overstatement"
    assert Decimal(result["difference_tco2e"]) == -1


def test_zero_emissions():
    result = verify_electricity_csv(
        evidence(quantity="0", reported="0")
    )

    assert result["status"] == "consistent"

    assert (
        result["difference_percent_of_calculated"]
        is None
    )


def test_assurance_not_granted():
    result = verify_electricity_csv(evidence())

    assert result["independent_assurance"] == "not_granted"

    assert (
        result["factor_status"]
        == "user_supplied_unverified"
    )

    assert not result["credit_deductions_applied"]


def test_execution_trace():
    result = verify_electricity_csv(evidence())

    assert len(result["execution_trace"]) == 5

    assert [
        item["stage"]
        for item in result["execution_trace"]
    ] == [
        "evidence_integrity",
        "schema_validation",
        "emissions_calculation",
        "claim_comparison",
        "assurance_review",
    ]

    assert all(
        item["duration_ms"] >= 0
        for item in result["execution_trace"]
    )


@pytest.mark.parametrize("value", [
    "-1",
    "NaN",
    "Infinity",
    "1e100",
    "",
    "abc",
    "9999999999999999",
])
def test_invalid_quantity(value):
    with pytest.raises(EvidenceValidationError):
        verify_electricity_csv(
            evidence(quantity=value)
        )


@pytest.mark.parametrize("raw", [
    b"",
    b"\xff\xfe",
    b"invalid,header\n1,2\n",
    b"\x00",
    b"x" * (1024 * 1024 + 1),
    evidence(unit="MWh"),
    evidence(period="2026-13"),
    evidence(activity="gas"),
    evidence(factor="-0.40"),
    evidence(reported="NaN"),
    evidence() + b"extra,row\n",
    HEADER.encode(),
])
def test_invalid_evidence(raw):
    with pytest.raises(EvidenceValidationError):
        verify_electricity_csv(raw)
