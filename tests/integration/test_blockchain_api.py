import hashlib

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.services.blockchain.gateway import (
    GatewayUnavailable,
    GatewayQueryFailed,
)

import sys
from pathlib import Path

security_tests = Path(__file__).resolve().parents[1] / "security"

if str(security_tests) not in sys.path:
    sys.path.insert(0, str(security_tests))

from test_authorization import role_client



PREFIX = "/api/blockchain"


def test_anonymous_blockchain_access_denied():

    client = TestClient(app)

    response = client.get(f"{PREFIX}/credits")

    assert response.status_code == 401


def test_auditor_global_ledger_access_denied(role_client):

    client, _ = role_client("auditor")

    response = client.get(f"{PREFIX}/credits")

    assert response.status_code == 403


@pytest.mark.parametrize(
    "role",
    ["sustainability", "verifier"],
)
def test_authorized_blockchain_access(role_client, role):

    client, _ = role_client(role)

    response = client.get(f"{PREFIX}/credits")

    assert response.status_code == 200

    assert {
        "CARBON-DEMO-001",
        "CARBON-VERIFIED-001",
        "CARBON-VERIFIED-002",
        "CARBON-GLOBAL-001",
    }.issubset({
        item["id"] for item in response.json()
    })


def test_blockchain_readiness(role_client):

    client, _ = role_client("verifier")

    response = client.get(f"{PREFIX}/status")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["registries"] == 2


def test_both_registry_inventories_match(role_client):

    client, _ = role_client("verifier")

    first = client.get(
        f"{PREFIX}/credits?registry=org1"
    )

    second = client.get(
        f"{PREFIX}/credits?registry=org2"
    )

    assert first.status_code == 200
    assert second.status_code == 200

    assert sorted(
        first.json(), key=lambda item: item["id"]
    ) == sorted(
        second.json(), key=lambda item: item["id"]
    )


def test_credit_history(role_client):

    client, _ = role_client("verifier")

    response = client.get(
        f"{PREFIX}/credits/CARBON-DEMO-001/history"
    )

    assert response.status_code == 200

    history = response.json()

    assert len(history) == 3

    assert len({
        item["transactionId"]
        for item in history
    }) == 3


def test_retired_credit(role_client):

    client, _ = role_client("verifier")

    response = client.get(
        f"{PREFIX}/credits/CARBON-DEMO-001"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "RETIRED"


def test_verification_policy(role_client):

    client, _ = role_client("verifier")

    response = client.get(f"{PREFIX}/policy")

    assert response.status_code == 200

    assert response.json()["simulated"] is True

    assert response.json()["externallyCertified"] is False


def test_origin_lookup(role_client):

    client, _ = role_client("verifier")

    response = client.get(
        f"{PREFIX}/origins/SOLAR-DEMO-003/2026"
    )

    assert response.status_code == 200

    assert len(response.json()["originId"]) == 64


def test_verified_allocation(role_client):

    client, _ = role_client("verifier")

    digest = hashlib.sha256(
        b"SIMULATED-SOLAR-PROJECT-002-VERIFIED-2026"
    ).hexdigest()

    response = client.get(
        f"{PREFIX}/verifications/Org1MSP/{digest}"
    )

    assert response.status_code == 200

    record = response.json()

    assert record["approvedQuantityKg"] == 2000
    assert record["issuedQuantityKg"] == 2000


def test_blockchain_summary(role_client):

    client, _ = role_client("verifier")

    response = client.get(f"{PREFIX}/summary")

    assert response.status_code == 200

    result = response.json()

    response = client.get(f"{PREFIX}/credits")
    assert response.status_code == 200

    records = response.json()

    active = [
        r for r in records if r["status"] == "ACTIVE"
    ]

    retired = [
        r for r in records if r["status"] == "RETIRED"
    ]

    assert len(records) >= 4
    assert result["total_credits"] == len(records)
    assert result["active_credits"] == len(active)
    assert result["retired_credits"] == len(retired)

    assert result["verified_credits"] == sum(
        bool(r.get("verificationPolicyId"))
        for r in records
    )

    assert result["active_quantity_kg"] == sum(
        r["quantityKgCO2e"] for r in active
    )

    assert result["retired_quantity_kg"] == sum(
        r["quantityKgCO2e"] for r in retired
    )

    assert result["total_quantity_kg"] == sum(
        r["quantityKgCO2e"] for r in records
    )

    assert result["gross_emissions_adjustment"] is False


@pytest.mark.parametrize(
    "path",
    [
        "/credits/invalid-id",
        "/credits?registry=unknown",
        "/origins/SOLAR-DEMO-003/1900",
        "/verifications/Org1MSP/invalid",
    ],
)
def test_invalid_blockchain_parameters(role_client, path):

    client, _ = role_client("verifier")

    response = client.get(PREFIX + path)

    assert response.status_code == 422


def test_write_operations_unavailable(role_client):

    client, _ = role_client("sustainability")

    response = client.post(
        f"{PREFIX}/credits",
        json={"id": "FORBIDDEN"},
    )

    assert response.status_code == 405


def test_gateway_unavailable(role_client, monkeypatch):

    client, _ = role_client("verifier")

    def unavailable(*args, **kwargs):

        raise GatewayUnavailable("Test failure")

    monkeypatch.setattr(
        "app.api.blockchain.gateway_get",
        unavailable,
    )

    response = client.get(f"{PREFIX}/credits")

    assert response.status_code == 503

    assert response.json()["detail"] == (
        "Blockchain temporarily unavailable"
    )


def test_gateway_query_failure(role_client, monkeypatch):

    client, _ = role_client("verifier")

    def failed(*args, **kwargs):

        raise GatewayQueryFailed("Internal test error")

    monkeypatch.setattr(
        "app.api.blockchain.gateway_get",
        failed,
    )

    response = client.get(f"{PREFIX}/credits")

    assert response.status_code == 502

    assert "Internal test error" not in response.text
