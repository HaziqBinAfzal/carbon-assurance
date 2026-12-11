import hashlib
import os

import pytest

from app.services.intelligence import orchestration
from app.services.intelligence import ledger_workflow

from tests.integration.test_intelligence_http import (
    account_factory,
    login,
    create_session,
    run_count,
)

BASE = "/api/intelligence/sessions"

RAW = b"credit_id\nCARBON-VERIFIED-001\n"

HEADERS = {
    "Content-Type": "text/csv",
    "X-Veridian-Instruction": (
        "Inspect carbon credit CARBON-VERIFIED-001 "
        "and verify its approved allocation"
    ),
    "X-Veridian-Filename": "carbon-credit.csv",
    "Origin": "http://testserver",
}


@pytest.mark.skipif(
    os.environ.get("VERIDIAN_LIVE_AI") != "1",
    reason="Live AI and Fabric validation is opt-in",
)
def test_authenticated_live_ledger(
    account_factory,
    monkeypatch,
):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.core.database import connect

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"

    calls = []
    original = ledger_workflow.inspect_carbon_credit

    def tracked_inspection(credit_id):
        calls.append(credit_id)
        return original(credit_id)

    monkeypatch.setattr(
        ledger_workflow,
        "inspect_carbon_credit",
        tracked_inspection,
    )

    with TestClient(app) as client:
        account = account_factory("sustainability")
        login(client, account)

        session_id = create_session(client)
        endpoint = f"{BASE}/{session_id}"

        proposal = client.post(
            f"{endpoint}/plan",
            content=RAW,
            headers=HEADERS,
        )

        assert proposal.status_code == 200, proposal.text
        plan = proposal.json()

        assert plan["plan"]["intent"] == (
            "inspect_carbon_credits"
        )

        assert plan["decision"] == "confirmation_required"
        assert plan["execution_authorized"] is False
        assert calls == []

        print("PASS: Local AI selected ledger inspection")
        print("PASS: No inspection before confirmation")

        confirmation = plan["confirmation"]
        token = confirmation["confirmation_token"]

        approved_headers = {
            **HEADERS,
            "X-Veridian-Confirmation": token,
        }

        response = client.post(
            f"{endpoint}/execute",
            content=RAW,
            headers=approved_headers,
        )

        assert response.status_code == 201, response.text

        body = response.json()
        result = body["result"]

        assert result["workflow"] == (
            "carbon_credit_inspection"
        )

        assert result["peer_consistency"] == "matched"
        assert result["origin_integrity"] == "passed"
        assert result["lifecycle_integrity"] == "passed"

        allocation = result["allocation"]

        assert allocation["approved_quantity_kg"] == 2000
        assert allocation["issued_quantity_kg"] == 2000
        assert allocation["remaining_quantity_kg"] == 0
        assert allocation["within_approved_allocation"] is True

        assert result["request_sha256"] == (
            hashlib.sha256(RAW).hexdigest()
        )

        assert result["ledger_mutated"] is False
        assert result["externally_certified"] is False

        assert calls == ["CARBON-VERIFIED-001"]

        print("PASS: Actual Fabric inspection completed")
        print("PASS: 2000 kg approved / 2000 kg issued")
        print("PASS: Evidence request hash matched")

        replay = client.post(
            f"{endpoint}/execute",
            content=RAW,
            headers=approved_headers,
        )

        assert replay.status_code == 409
        assert len(calls) == 1

        history = client.get(endpoint)

        assert history.status_code == 200
        assert token not in history.text
        assert "allocation_reconciled" in history.text

        print("PASS: Replay rejected")
        print("PASS: Result persisted")
        print("PASS: Confirmation token not exposed")
