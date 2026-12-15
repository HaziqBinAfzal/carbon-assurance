from copy import deepcopy

import pytest

from app.services.compliance.controls import evaluate_controls


def evidence():
    return {
        "activity_records": [{
            "id": "ACT-001",
            "scope": 2,
            "quantity": "10000",
            "kg_co2e_per_unit": "0.40",
            "emissions_tco2e": "4.00",
        }],
        "emissions": {
            "scope1_tco2e": "0",
            "scope2_tco2e": "4",
            "scope3_tco2e": "0",
            "known_total_tco2e": "4",
            "missing_scopes": [1, 3],
            "credit_deductions_applied": False,
        },
    }


def statuses(data):
    return {
        item["control_id"]: item["status"]
        for item in evaluate_controls(data)
    }


def test_valid_inventory():
    assert set(statuses(evidence()).values()) == {"PASSED"}


@pytest.mark.parametrize("data", [None, {}, [], "invalid", 42])
def test_missing_evidence(data):
    assert set(statuses(data).values()) == {"MISSING_EVIDENCE"}


def test_duplicate_activity():
    data = evidence()
    data["activity_records"].append(
        deepcopy(data["activity_records"][0])
    )
    result = statuses(data)
    assert result["ESG-002"] == "FAILED"
    assert result["ESG-004"] == "REVIEW_REQUIRED"


@pytest.mark.parametrize(
    "value",
    ["NaN", "Infinity", "-1", "invalid", "1e999999", True, None],
)
def test_invalid_quantity(value):
    data = evidence()
    data["activity_records"][0]["quantity"] = value
    assert statuses(data)["ESG-003"] == "FAILED"


@pytest.mark.parametrize("scope", [0, 4, True, "2", None])
def test_invalid_scope(scope):
    data = evidence()
    data["activity_records"][0]["scope"] = scope
    assert statuses(data)["ESG-003"] == "FAILED"


def test_incorrect_calculation():
    data = evidence()
    data["activity_records"][0]["emissions_tco2e"] = "3"
    assert statuses(data)["ESG-003"] == "FAILED"


def test_incorrect_inventory():
    data = evidence()
    data["emissions"]["known_total_tco2e"] = "3"
    result = statuses(data)
    assert result["ESG-004"] == "FAILED"
    assert result["ESG-005"] == "REVIEW_REQUIRED"


def test_incorrect_missing_scopes():
    data = evidence()
    data["emissions"]["missing_scopes"] = []
    assert statuses(data)["ESG-004"] == "FAILED"


def test_credit_deduction():
    data = evidence()
    data["emissions"]["credit_deductions_applied"] = True
    assert statuses(data)["ESG-005"] == "FAILED"


def test_missing_deduction_indicator():
    data = evidence()
    del data["emissions"]["credit_deductions_applied"]
    assert statuses(data)["ESG-005"] == "MISSING_EVIDENCE"


def test_malformed_emissions():
    data = evidence()
    data["emissions"] = "invalid"
    assert statuses(data)["ESG-004"] == "FAILED"


def test_malformed_activity():
    data = evidence()
    data["activity_records"] = [None]
    result = statuses(data)
    assert result["ESG-002"] == "FAILED"
    assert result["ESG-003"] == "FAILED"
