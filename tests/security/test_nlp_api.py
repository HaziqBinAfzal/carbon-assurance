from fastapi.testclient import TestClient

from app.main import app
from app.services.analytics.nlp_service import (
    analyze_report,
    DEMO_REPORT,
)

from test_authorization import role_client


PATH = "/api/periods/2026-11/nlp-reports"

PAYLOAD = {
    "title": "November sustainability statement",
    "baseline_period_id": "2026-10",
    "text": DEMO_REPORT,
}


def test_anonymous():

    with TestClient(app) as client:
        assert client.get(PATH).status_code == 401
        assert client.post(PATH, json=PAYLOAD).status_code == 401


def test_sustainability(role_client):

    client, _ = role_client("sustainability")

    response = client.post(PATH, json=PAYLOAD)

    assert response.status_code == 200

    result = response.json()

    assert result["claim_count"] == 5
    assert result["contradictions"] == 1

    assert [c["status"] for c in result["claims"]] == [
        "contradicted",
        "numerically_consistent",
        "insufficient_evidence",
        "requires_substantiation",
        "future_target",
    ]

    assert result["claims"][0]["discrepancy_pp"] == 45


def test_verifier(role_client):

    client, _ = role_client("verifier")

    assert client.get(PATH).status_code == 200
    assert client.post(PATH, json=PAYLOAD).status_code == 403


def test_auditor(role_client):

    client, _ = role_client("auditor")

    assert client.get(PATH).status_code == 403
    assert client.post(PATH, json=PAYLOAD).status_code == 403


def test_invalid_baseline(role_client):

    client, _ = role_client("sustainability")

    assert client.post(PATH, json={
        **PAYLOAD,
        "baseline_period_id": "2026-11",
    }).status_code == 422


def test_foreign_origin(role_client):

    client, _ = role_client("sustainability")

    assert client.post(
        PATH,
        json=PAYLOAD,
        headers={"Origin": "https://untrusted.example"},
    ).status_code == 403


def test_idempotence():

    args = (
        "2026-11",
        "2026-10",
        PAYLOAD["title"],
        DEMO_REPORT,
        "SYSTEM-DEMO",
    )

    assert (
        analyze_report(*args)["assessment_id"]
        == analyze_report(*args)["assessment_id"]
    )


def test_frontend():

    with TestClient(app) as client:

        assert 'id="nlp-monitor"' in client.get("/").text

        assert client.get(
            "/static/js/nlp.js"
        ).status_code == 200
