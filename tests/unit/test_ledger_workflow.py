import hashlib

import pytest

from app.services.intelligence import ledger_workflow as lw

from app.services.intelligence.planner import Intent

from app.services.intelligence.workflow_registry import (
    resolve_workflow,
    validate_workflow,
)

RAW = b"credit_id\nCARBON-VERIFIED-001\n"


def test_registered():
    workflow = resolve_workflow(Intent.LEDGER)

    assert workflow.workflow_id == "carbon_credit_inspection"
    assert workflow.engine == "ledger"
    assert workflow.media_type == "text/csv"


def test_validation_does_not_query_fabric(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Fabric queried during validation")

    monkeypatch.setattr(
        lw, "inspect_carbon_credit", forbidden
    )

    monkeypatch.setattr(
        lw, "read_consistent", forbidden
    )

    assert validate_workflow(Intent.LEDGER, RAW) == {
        "credit_id": "CARBON-VERIFIED-001"
    }


@pytest.mark.parametrize("raw", [
    b"",
    b"\xff",
    b"wrong_header\nCARBON-VERIFIED-001\n",
    b"credit_id\n",
    b"credit_id\nABC\nDEF\n",
    b"credit_id\nABC,DEF\n",
    b"credit_id\n../../secret\n",
    b"credit_id\nabc\n",
    b"credit_id\nAB\n",
    b"credit_id\n" + b"A" * 4096,
    "credit_id\nABC\n",
])
def test_invalid_requests(raw):
    with pytest.raises(ValueError):
        lw.validate_ledger_csv(raw)


def test_legacy_execution_trace(monkeypatch):
    credit = {
        "id": "CARBON-VERIFIED-001",
        "quantityKgCO2e": 1000,
        "ownerMSP": "Org1MSP",
        "status": "ACTIVE",
        "verificationPolicyId": "",
    }

    monkeypatch.setattr(
        lw,
        "inspect_carbon_credit",
        lambda credit_id: {
            "workflow": lw.WORKFLOW_ID,
            "credit_id": credit_id,
            "credit": credit,
            "peer_consistency": "matched",
            "lifecycle_integrity": "passed",
            "origin_integrity": "passed",
            "verification_status": "legacy_policy_missing",
        },
    )

    result = lw.execute_ledger_csv(RAW)

    assert result["allocation"] is None
    assert result["request_sha256"] == (
        hashlib.sha256(RAW).hexdigest()
    )

    assert len(result["execution_trace"]) == 5

    registry = result["execution_trace"][-1]
    assert registry["stage"] == "test_registry_reconciliation"
    assert registry["status"] == "flagged"
    assert registry["result"]["decision"] == "BLOCK"
    assert registry["result"]["conflict_count"] == 1
    assert registry["result"]["simulated"] is True
    assert registry["result"]["ledger_mutated"] is False

    for event in result["execution_trace"]:
        assert isinstance(event["result"], dict)
        assert event["duration_ms"] >= 0

    assert result["execution_trace"][2]["status"] == "pending"
    assert result["execution_trace"][3]["status"] == "pending"

    summary = lw.summarize_ledger(result)

    assert "Legacy credit" in summary
    assert "simulated" in summary
    assert "No ledger transaction" in summary
