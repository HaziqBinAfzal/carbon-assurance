import os
import hashlib

import pytest
from fastapi.testclient import TestClient

from app.core.database import connect
from app.main import app
from app.services.analytics.benchmark_data import seed
from app.services.intelligence import greenwashing_workflow

from tests.integration.test_intelligence_http import (
    account_factory,
    login,
    create_session,
    run_count,
)


@pytest.mark.skipif(
    os.environ.get("VERIDIAN_LIVE_AI") != "1",
    reason="Live AI verification is opt-in",
)
def test_authenticated_greenwashing(account_factory, monkeypatch):
    with connect() as conn:
        assert conn.execute(
            "SELECT current_database()"
        ).fetchone()[0] == "veridian_test"

    seed()

    raw = (
        b"period_id,baseline_period_id,claim_text\n"
        b"2026-11,2026-10,Scope 2 emissions decreased by 20%.\n"
    )

    headers = {
        "Content-Type": "text/csv",
        "X-Veridian-Instruction":
            "Analyze this sustainability claim for greenwashing",
        "X-Veridian-Filename": "greenwashing.csv",
        "Origin": "http://testserver",
    }

    calls = []
    original = greenwashing_workflow.extract_claims

    def tracked_extraction(text):
        calls.append(text)
        return original(text)

    monkeypatch.setattr(
        greenwashing_workflow,
        "extract_claims",
        tracked_extraction,
    )

    with TestClient(app) as client:
        account = account_factory("sustainability")
        login(client, account)
        session_id = create_session(client)

        endpoint = f"/api/intelligence/sessions/{session_id}"

        proposal = client.post(
            f"{endpoint}/plan",
            content=raw,
            headers=headers,
        )

        assert proposal.status_code == 200, proposal.text

        plan = proposal.json()

        assert plan["plan"]["intent"] == "analyze_sustainability_claim"
        assert plan["decision"] == "confirmation_required"
        assert plan["execution_authorized"] is False
        assert calls == []

        token = plan["confirmation"]["confirmation_token"]

        approved = {
            **headers,
            "X-Veridian-Confirmation": token,
        }

        response = client.post(
            f"{endpoint}/execute",
            content=raw,
            headers=approved,
        )

        assert response.status_code == 201, response.text

        result = response.json()["result"]

        assert result["workflow"] == "greenwashing_claim_analysis"
        assert result["status"] == "discrepancy_detected"
        assert result["contradictions"] == 1
        assert result["claims"][0]["actual_change_pct"] == 25.0
        assert result["claims"][0]["discrepancy_pp"] == 45.0
        assert len(result["ml_assessments"]) == 1
        assert result["benchmark"]["status"] == "assessed"
        assert result["request_sha256"] == hashlib.sha256(raw).hexdigest()
        assert result["fraud_determination"] is False
        assert result["human_review_required"] is True
        assert result["synthetic_training_data"] is True
        assert result["synthetic_peer_data"] is True
        assert len(calls) == 1

        replay = client.post(
            f"{endpoint}/execute",
            content=raw,
            headers=approved,
        )

        assert replay.status_code == 409
        assert len(calls) == 1

        history = client.get(endpoint)

        assert history.status_code == 200
        assert token not in history.text
        assert "discrepancy_detected" in history.text

        print("PASS: Local AI classification")
        print("PASS: Confirmation-controlled execution")
        print("PASS: NLP, ML and benchmarking")
        print("PASS: Replay protection")
        print("PASS: Persistent verification history")
        print("Duration:", result["duration_ms"], "ms")
