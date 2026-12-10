from fastapi.testclient import TestClient

from app.main import app
from app.services.analytics.esg_service import assess_all

from test_authorization import role_client


PATH = "/api/periods/2026-11/esg-assessments"


def test_anonymous_esg():

    with TestClient(app) as client:
        assert client.get(PATH).status_code == 401


def test_sustainability_assessment(role_client):

    client, _ = role_client("sustainability")

    response = client.get(PATH)

    assert response.status_code == 200

    data = response.json()

    assert data["simulated"] is True
    assert data["assessments"]

    result = data["assessments"][0]["result"]

    assert result["inputs"]["claimed_change_pct"] == -20
    assert result["inputs"]["actual_change_pct"] == 25
    assert result["inputs"]["discrepancy_pp"] == 45
    assert result["numerical_contradiction"] is True


def test_verifier_access(role_client):

    client, _ = role_client("verifier")

    assert client.get(PATH).status_code == 200


def test_auditor_baseline_protection(role_client):

    client, _ = role_client("auditor")

    assert client.get(PATH).status_code == 403


def test_empty_period(role_client):

    client, _ = role_client("sustainability")

    response = client.get(
        "/api/periods/2026-10/esg-assessments"
    )

    assert response.status_code == 200
    assert response.json()["assessments"] == []


def test_idempotent_assessment():

    assert assess_all() == 0
    assert assess_all() == 0


def test_esg_frontend():

    with TestClient(app) as client:

        assert 'id="esg-intelligence"' in client.get("/").text

        assert client.get(
            "/static/js/esg.js"
        ).status_code == 200
