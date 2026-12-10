import hashlib
import os
import sys
import time

from pathlib import Path
from uuid import uuid5, NAMESPACE_URL

import pytest

security_tests = Path(__file__).resolve().parents[1] / "security"

if str(security_tests) not in sys.path:
    sys.path.insert(0, str(security_tests))

from test_authorization import role_client


pytestmark = pytest.mark.skipif(
    os.environ.get("CARBON_LIVE_TEST") != "1",
    reason="Explicit live execution required",
)

PREFIX = "/api/blockchain"
CREDIT = "CARBON-LIVE-DEMO-001"
PROJECT = "SOLAR-LIVE-DEMO-001"

EVIDENCE = hashlib.sha256(
    b"SIMULATED-CARBON-REDUCTION-LIVE-DEMO-2026"
).hexdigest()

ORIGIN = {
    "Origin": "http://127.0.0.1:18175"
}


def execute(client, label, operation, expected=200, **fields):

    payload = {
        "request_id": str(uuid5(
            NAMESPACE_URL,
            f"carbon-assurance/live-demo-v1/{label}",
        )),
        "operation": operation,
        **fields,
    }

    response = client.post(
        f"{PREFIX}/transactions",
        json=payload,
        headers=ORIGIN,
    )

    assert response.status_code == expected, response.text

    if expected == 403:
        print(f"PASS: {label} rejected")
        return None

    receipt = response.json()["receipt"]

    if expected == 422:
        assert receipt["status"] == "NOT_SUBMITTED"
        print(f"PASS: {label} rejected")
        return None

    assert receipt["status"] == "COMMITTED"

    result = receipt["response"]

    assert result["validationCode"] == "VALID"
    assert len(result["transactionId"]) == 64
    assert isinstance(result["blockNumber"], int)

    persisted = client.get(
        f"{PREFIX}/transactions/{payload['request_id']}"
    )

    assert persisted.status_code == 200
    assert persisted.json()["transaction_id"] == result["transactionId"]

    replay = client.post(
        f"{PREFIX}/transactions",
        json=payload,
        headers=ORIGIN,
    )

    assert replay.status_code == 200
    assert replay.json()["replayed"] is True
    assert replay.json()["receipt"]["transaction_id"] == result["transactionId"]

    print(
        f"PASS: {label} | "
        f"block={result['blockNumber']} | "
        f"tx={result['transactionId']}"
    )

    return result


def test_live_carbon_lifecycle(role_client):

    issuer, _ = role_client("sustainability")
    verifier, _ = role_client("verifier")
    auditor, _ = role_client("auditor")

    common = {
        "projectId": PROJECT,
        "quantityKg": 1000,
        "vintage": 2026,
        "evidenceHash": EVIDENCE,
    }

    approval = execute(
        verifier,
        "approval",
        "approve",
        issuerMSP="Org1MSP",
        **common,
    )

    assert approval["signerRole"] == "verifier"
    assert approval["registry"] == "org2"

    issuance = execute(
        issuer,
        "issuance",
        "issue",
        creditId=CREDIT,
        **common,
    )

    assert issuance["signerRole"] == "issuer"
    assert issuance["registry"] == "org1"

    execute(
        issuer,
        "duplicate",
        "issue",
        expected=422,
        creditId=CREDIT,
        **common,
    )

    execute(
        issuer,
        "allocation-reuse",
        "issue",
        expected=422,
        creditId="CARBON-LIVE-DUPLICATE-001",
        **common,
    )

    execute(
        auditor,
        "auditor-denied",
        "retire",
        expected=403,
        creditId=CREDIT,
        reason="Unauthorized retirement test",
    )

    retirement = execute(
        issuer,
        "retirement",
        "retire",
        creditId=CREDIT,
        reason="Simulated examination lifecycle completed",
    )

    assert retirement["signerRole"] == "operator"

    execute(
        issuer,
        "retired-transfer",
        "transfer",
        expected=422,
        creditId=CREDIT,
        destinationMSP="Org2MSP",
    )

    for _ in range(15):

        first = issuer.get(
            f"{PREFIX}/credits/{CREDIT}?registry=org1"
        )

        second = verifier.get(
            f"{PREFIX}/credits/{CREDIT}?registry=org2"
        )

        if (
            first.status_code == 200
            and second.status_code == 200
            and first.json() == second.json()
            and first.json()["status"] == "RETIRED"
        ):
            break

        time.sleep(1)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()

    credit = first.json()

    assert credit["status"] == "RETIRED"
    assert credit["quantityKgCO2e"] == 1000
    assert credit["verifierMSP"] == "Org2MSP"
    assert credit["verificationTxId"] == approval["transactionId"]

    history = issuer.get(
        f"{PREFIX}/credits/{CREDIT}/history"
    )

    assert history.status_code == 200

    txids = {
        entry["transactionId"]
        for entry in history.json()
    }

    assert issuance["transactionId"] in txids
    assert retirement["transactionId"] in txids

    allocation = verifier.get(
        f"{PREFIX}/verifications/Org1MSP/{EVIDENCE}"
    )

    assert allocation.status_code == 200
    assert allocation.json()["approvedQuantityKg"] == 1000
    assert allocation.json()["issuedQuantityKg"] == 1000

    records = issuer.get(f"{PREFIX}/credits")

    assert records.status_code == 200
    assert len(records.json()) == 5

    print("PASS: Both registries agree on retired credit")
    print("PASS: Five genuine blockchain credits recorded")
    print("=== LIVE BLOCKCHAIN LIFECYCLE PASSED ===")
