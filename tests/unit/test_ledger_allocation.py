import copy

import pytest

from app.services.intelligence.ledger_allocation import (
    inspect_allocation,
)
from app.services.intelligence.ledger_adapter import (
    LedgerAssessmentError,
)


@pytest.fixture
def evidence():
    first = {
        "id": "CARBON-TEST-001",
        "projectId": "SOLAR-TEST-001",
        "originRegistry": "Org1MSP",
        "ownerMSP": "Org1MSP",
        "quantityKgCO2e": 1000,
        "vintage": 2026,
        "evidenceHash": "a" * 64,
        "status": "ACTIVE",
        "issuedAt": "2026-12-01T10:00:00Z",
        "updatedAt": "2026-12-01T10:00:00Z",
        "retiredAt": "",
        "retirementReason": "",
        "transactionId": "b" * 64,
        "verificationPolicyId": "CARBON-DEMO-POLICY-V1",
        "verificationTxId": "c" * 64,
        "verifierMSP": "Org2MSP",
        "simulated": True,
    }

    second = {
        **first,
        "id": "CARBON-TEST-002",
        "transactionId": "d" * 64,
    }

    verification = {
        "policyId": first["verificationPolicyId"],
        "projectId": first["projectId"],
        "issuerMSP": "Org1MSP",
        "verifierMSP": "Org2MSP",
        "evidenceHash": first["evidenceHash"],
        "vintage": 2026,
        "approvedQuantityKg": 2000,
        "issuedQuantityKg": 2000,
        "transactionId": "c" * 64,
        "status": "APPROVED",
        "simulated": True,
    }

    policy = {
        "id": first["verificationPolicyId"],
        "minimumVintage": 2000,
        "maximumVintage": 2100,
        "maximumQuantityKg": 1000000000,
        "independentRegistryRequired": True,
        "evidenceHashRequired": True,
        "simulated": True,
        "externallyCertified": False,
    }

    return first, verification, [first, second], policy


def test_valid_allocation(evidence):
    result = inspect_allocation(*evidence)

    assert result["status"] == "reconciled"
    assert result["issued_quantity_kg"] == 2000
    assert result["remaining_quantity_kg"] == 0
    assert len(result["associated_credit_ids"]) == 2
    assert result["externally_certified"] is False
    assert result["external_double_counting"] == "not_determined"


def test_remaining_allocation(evidence):
    evidence[1]["approvedQuantityKg"] = 3000

    result = inspect_allocation(*evidence)

    assert result["remaining_quantity_kg"] == 1000


def test_retirement_preserves_allocation(evidence):
    evidence[2][1].update({
        "status": "RETIRED",
        "retiredAt": "2026-12-01T12:00:00Z",
        "retirementReason": "Test retirement",
    })

    result = inspect_allocation(*evidence)

    assert result["active_quantity_kg"] == 1000
    assert result["retired_quantity_kg"] == 1000
    assert result["remaining_quantity_kg"] == 0


@pytest.mark.parametrize("field,value", [
    ("approvedQuantityKg", 1000),
    ("approvedQuantityKg", True),
    ("issuedQuantityKg", 1000),
    ("issuedQuantityKg", -1),
    ("issuedQuantityKg", True),
    ("verifierMSP", "Org1MSP"),
    ("issuerMSP", "Org2MSP"),
    ("evidenceHash", "f" * 64),
    ("transactionId", "f" * 64),
    ("projectId", "OTHER-PROJECT"),
    ("vintage", 2025),
    ("status", "REVOKED"),
    ("simulated", False),
    ("policyId", "UNKNOWN-POLICY"),
])
def test_invalid_verification(evidence, field, value):
    evidence[1][field] = value

    with pytest.raises(LedgerAssessmentError):
        inspect_allocation(*evidence)


@pytest.mark.parametrize("field,value", [
    ("externallyCertified", True),
    ("independentRegistryRequired", False),
    ("evidenceHashRequired", False),
    ("maximumQuantityKg", 1000),
    ("minimumVintage", 2027),
])
def test_invalid_policy(evidence, field, value):
    evidence[3][field] = value

    with pytest.raises(LedgerAssessmentError):
        inspect_allocation(*evidence)


def test_duplicate_credit(evidence):
    evidence[2].append(copy.deepcopy(evidence[0]))

    with pytest.raises(LedgerAssessmentError, match="Duplicate"):
        inspect_allocation(*evidence)


def test_missing_credit(evidence):
    evidence[2].pop(0)

    with pytest.raises(LedgerAssessmentError, match="missing"):
        inspect_allocation(*evidence)


def test_conflicting_origin(evidence):
    evidence[2][1]["evidenceHash"] = "f" * 64

    with pytest.raises(LedgerAssessmentError, match="Conflicting"):
        inspect_allocation(*evidence)


def test_excess_issuance(evidence):
    evidence[2].append({
        **evidence[0],
        "id": "CARBON-TEST-003",
        "transactionId": "e" * 64,
    })

    with pytest.raises(LedgerAssessmentError):
        inspect_allocation(*evidence)


def test_unrelated_credit_excluded(evidence):
    evidence[2].append({
        **evidence[0],
        "id": "CARBON-OTHER-001",
        "projectId": "OTHER-PROJECT",
        "verificationTxId": "f" * 64,
        "transactionId": "e" * 64,
    })

    result = inspect_allocation(*evidence)

    assert result["issued_quantity_kg"] == 2000
    assert len(result["associated_credit_ids"]) == 2
