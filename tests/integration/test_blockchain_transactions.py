import sys
from pathlib import Path
from uuid import uuid4

import pytest

from fastapi.testclient import TestClient

from app.main import app

security_tests = Path(__file__).resolve().parents[1] / "security"

if str(security_tests) not in sys.path:
    sys.path.insert(0, str(security_tests))

from test_authorization import role_client


PREFIX = "/api/blockchain/transactions"

ORIGIN = {
    "Origin": "http://127.0.0.1:18175",
}


def issue_request():
    return {
        "request_id": str(uuid4()),
        "operation": "issue",
        "creditId": "CARBON-API-TEST-001",
        "projectId": "SOLAR-API-TEST-001",
        "quantityKg": 1000,
        "vintage": 2026,
        "evidenceHash": "a" * 64,
    }


def approve_request():
    return {
        "request_id": str(uuid4()),
        "operation": "approve",
        "issuerMSP": "Org1MSP",
        "projectId": "SOLAR-API-TEST-001",
        "quantityKg": 1000,
        "vintage": 2026,
        "evidenceHash": "a" * 64,
    }


@pytest.fixture
def fake_gateway(monkeypatch):
    calls = []

    def submit(payload):
        calls.append(payload.copy())

        return {
            "status": "COMMITTED",
            "transactionId": "a" * 64,
            "validationCode": "VALID",
            "blockNumber": 100,
            "operation": payload["operation"],
        }

    monkeypatch.setattr(
        "app.api.blockchain_transactions.submit_transaction",
        submit,
    )

    return calls


def test_anonymous_write_blocked():
    client = TestClient(app)

    result = client.post(
        PREFIX,
        json=issue_request(),
        headers=ORIGIN,
    )

    assert result.status_code == 401


def test_auditor_write_blocked(role_client):
    client, _ = role_client("auditor")

    result = client.post(
        PREFIX,
        json=issue_request(),
        headers=ORIGIN,
    )

    assert result.status_code == 403


def test_sustainability_cannot_verify(
    role_client,
    fake_gateway,
):
    client, _ = role_client("sustainability")

    result = client.post(
        PREFIX,
        json=approve_request(),
        headers=ORIGIN,
    )

    assert result.status_code == 403
    assert not fake_gateway


def test_verifier_cannot_issue(
    role_client,
    fake_gateway,
):
    client, _ = role_client("verifier")

    result = client.post(
        PREFIX,
        json=issue_request(),
        headers=ORIGIN,
    )

    assert result.status_code == 403
    assert not fake_gateway


def test_registry_override_blocked(
    role_client,
    fake_gateway,
):
    client, _ = role_client("sustainability")

    payload = issue_request()
    payload["registry"] = "org2"

    result = client.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    )

    assert result.status_code == 422
    assert not fake_gateway


def test_issuer_registry_selected_by_backend(
    role_client,
    fake_gateway,
):
    client, _ = role_client("sustainability")

    result = client.post(
        PREFIX,
        json=issue_request(),
        headers=ORIGIN,
    )

    assert result.status_code == 200
    assert fake_gateway[0]["registry"] == "org1"
    assert result.json()["receipt"]["status"] == "COMMITTED"


def test_verifier_registry_selected_by_backend(
    role_client,
    fake_gateway,
):
    client, _ = role_client("verifier")

    result = client.post(
        PREFIX,
        json=approve_request(),
        headers=ORIGIN,
    )

    assert result.status_code == 200
    assert fake_gateway[0]["registry"] == "org2"


def test_self_verification_blocked(
    role_client,
    fake_gateway,
):
    client, _ = role_client("verifier")

    payload = approve_request()
    payload["issuerMSP"] = "Org2MSP"

    result = client.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    )

    assert result.status_code == 422
    assert not fake_gateway


def test_duplicate_request_not_resubmitted(
    role_client,
    fake_gateway,
):
    client, _ = role_client("sustainability")

    payload = issue_request()

    first = client.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    )

    second = client.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    )

    assert first.status_code == 200
    assert second.status_code == 200

    assert second.json()["replayed"] is True
    assert len(fake_gateway) == 1


def test_request_id_payload_conflict(
    role_client,
    fake_gateway,
):
    client, _ = role_client("sustainability")

    payload = issue_request()

    assert client.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    ).status_code == 200

    payload["quantityKg"] = 2000

    result = client.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    )

    assert result.status_code == 409
    assert len(fake_gateway) == 1


def test_receipt_persistence(
    role_client,
    fake_gateway,
):
    client, _ = role_client("sustainability")

    payload = issue_request()

    assert client.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    ).status_code == 200

    result = client.get(
        f"{PREFIX}/{payload['request_id']}"
    )

    assert result.status_code == 200

    receipt = result.json()

    assert receipt["status"] == "COMMITTED"
    assert receipt["transaction_id"] == "a" * 64
    assert receipt["completed_at"] is not None


def test_cross_actor_receipt_denied(
    role_client,
    fake_gateway,
):
    owner, _ = role_client("sustainability")
    other, _ = role_client("verifier")

    payload = issue_request()

    assert owner.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    ).status_code == 200

    result = other.get(
        f"{PREFIX}/{payload['request_id']}"
    )

    assert result.status_code == 404


def test_unknown_outcome_not_retried(
    role_client,
    monkeypatch,
):
    client, _ = role_client("sustainability")

    calls = []

    def uncertain(payload):
        calls.append(payload)

        return {
            "status": "UNKNOWN",
            "message": "Test uncertain outcome",
        }

    monkeypatch.setattr(
        "app.api.blockchain_transactions.submit_transaction",
        uncertain,
    )

    payload = issue_request()

    first = client.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    )

    second = client.post(
        PREFIX,
        json=payload,
        headers=ORIGIN,
    )

    assert first.status_code == 503
    assert second.status_code == 503

    assert second.json()["replayed"] is True
    assert len(calls) == 1


def test_smart_contract_rejection_recorded(
    role_client,
    monkeypatch,
):
    client, _ = role_client("sustainability")

    monkeypatch.setattr(
        "app.api.blockchain_transactions.submit_transaction",
        lambda payload: {
            "status": "NOT_SUBMITTED",
            "transactionId": "b" * 64,
            "message": "Endorsement unsuccessful",
        },
    )

    result = client.post(
        PREFIX,
        json=issue_request(),
        headers=ORIGIN,
    )

    assert result.status_code == 422

    assert result.json()["receipt"]["status"] == (
        "NOT_SUBMITTED"
    )


def test_cross_origin_write_blocked(
    role_client,
    fake_gateway,
):
    client, _ = role_client("sustainability")

    result = client.post(
        PREFIX,
        json=issue_request(),
        headers={
            "Origin": "https://untrusted.example",
        },
    )

    assert result.status_code == 403
    assert not fake_gateway


@pytest.mark.parametrize(
    "operation,fields",
    [
        (
            "transfer",
            {
                "creditId": "CARBON-API-TEST-001",
                "destinationMSP": "Org2MSP",
            },
        ),
        (
            "retire",
            {
                "creditId": "CARBON-API-TEST-001",
                "reason": "Simulated retirement",
            },
        ),
    ],
)
def test_authorized_operator_requests(
    role_client,
    fake_gateway,
    operation,
    fields,
):
    client, _ = role_client("sustainability")

    result = client.post(
        PREFIX,
        json={
            "request_id": str(uuid4()),
            "operation": operation,
            **fields,
        },
        headers=ORIGIN,
    )

    assert result.status_code == 200

    assert fake_gateway[0]["registry"] == "org1"
    assert fake_gateway[0]["operation"] == operation


@pytest.fixture(autouse=True)
def isolated_transaction_receipts(monkeypatch):
    from app.core.database import connect
    from app.services.blockchain import transaction_audit
    from psycopg import sql

    schema = "transaction_test_" + uuid4().hex

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL("CREATE SCHEMA {}").format(
                    sql.Identifier(schema)
                )
            )

            for table in (
                "blockchain_transaction_requests",
                "audit_events",
            ):
                cur.execute(
                    sql.SQL(
                        "CREATE TABLE {}.{} "
                        "(LIKE public.{} INCLUDING ALL)"
                    ).format(
                        sql.Identifier(schema),
                        sql.Identifier(table),
                        sql.Identifier(table),
                    )
                )

    def test_connect():
        conn = connect()

        conn.execute(
            sql.SQL(
                "SET search_path TO {}, public"
            ).format(
                sql.Identifier(schema)
            )
        )

        conn.commit()
        return conn

    monkeypatch.setattr(
        transaction_audit,
        "connect",
        test_connect,
    )

    try:
        yield
    finally:
        with connect() as conn:
            conn.execute(
                sql.SQL(
                    "DROP SCHEMA {} CASCADE"
                ).format(
                    sql.Identifier(schema)
                )
            )
