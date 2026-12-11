import os
import hashlib

import pytest
from fastapi.testclient import TestClient

from app.core.database import connect
from app.main import app
from app.services.audit.evidence import collect_evidence

from tests.integration.test_intelligence_http import (
    account_factory,
    login,
    create_session,
)


@pytest.mark.skipif(
    os.environ.get("VERIDIAN_LIVE_AI") != "1",
    reason="Live AI verification is opt-in",
)
@pytest.mark.parametrize(
    "intent,workflow,instruction,filename,raw",
    [
        (
            "review_regulatory_requirements",
            "regulatory_readiness_review",
            "Review regulatory disclosure readiness for CSRD and SEC",
            "compliance.csv",
            b"period_id\n2026-11\n",
        ),
        (
            "inspect_software_quality",
            "software_quality_review",
            "Inspect the latest software quality gate test results",
            "quality.csv",
            b"report\nlatest\n",
        ),
    ],
)
def test_final_engines(
    account_factory, intent, workflow,
    instruction, filename, raw,
):
    with connect() as conn:
        assert conn.execute(
            "SELECT current_database()"
        ).fetchone()[0] == "veridian_test"

    if intent == "review_regulatory_requirements":
        collect_evidence(
            "2026-11", "USER-SUSTAINABILITY"
        )

    headers = {
        "Content-Type": "text/csv",
        "X-Veridian-Instruction": instruction,
        "X-Veridian-Filename": filename,
        "Origin": "http://testserver",
    }

    with TestClient(app) as client:
        account = account_factory("sustainability")
        login(client, account)
        session = create_session(client)

        endpoint = f"/api/intelligence/sessions/{session}"

        response = client.post(
            f"{endpoint}/plan",
            content=raw,
            headers=headers,
        )

        assert response.status_code == 200, response.text

        plan = response.json()

        assert plan["plan"]["intent"] == intent
        assert plan["decision"] == "confirmation_required"
        assert plan["execution_authorized"] is False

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

        assert result["workflow"] == workflow
        assert result["request_sha256"] == hashlib.sha256(raw).hexdigest()
        assert result["human_review_required"] is True

        if intent == "review_regulatory_requirements":
            assert result["assessment"]["snapshot_integrity_valid"]
            assert result["regulatory_compliance"] == "not_determined"
            assert result["live_regulatory_status_verified"] is False
            assert len(result["assessment"]["checks"]) == 11

        else:
            assert result["quality_report"]["stages_passed"] == 9
            assert result["status"] == "historical_gate_passed"
            assert result["tests_executed_now"] is False
            assert result["current_build_verified"] is False

        replay = client.post(
            f"{endpoint}/execute",
            content=raw,
            headers=approved,
        )

        assert replay.status_code == 409

        history = client.get(endpoint)

        assert history.status_code == 200
        assert token not in history.text
        assert workflow in history.text

        print("PASS:", workflow)
        print("Duration:", result["duration_ms"], "ms")
