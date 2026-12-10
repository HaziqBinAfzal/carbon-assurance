from fastapi.testclient import TestClient

from app.main import app
from app.core.database import connect

from test_authorization import role_client


def live_period():

    with connect() as connection:

        return connection.execute("""
            SELECT period_id FROM telemetry_events
            ORDER BY event_timestamp DESC
            LIMIT 1
        """).fetchone()[0]


def test_anonymous_anomalies():

    with TestClient(app) as client:

        assert client.get(
            "/api/periods/2026-11/anomalies"
        ).status_code == 401


def test_anomaly_period_access(role_client):

    client, _ = role_client("auditor")

    assert client.get(
        f"/api/periods/{live_period()}/anomalies"
    ).status_code == 403

    assert client.get(
        "/api/periods/2026-11/anomalies"
    ).status_code == 200


def test_anomaly_statistics(role_client):

    client, _ = role_client("sustainability")

    response = client.get(
        f"/api/periods/{live_period()}/anomalies"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["assessed_events"] > 0
    assert data["simulated"] is True
    assert len(data["models"]) == 2
    assert data["pending_assessment"] >= 0


def test_anomaly_interface():

    with TestClient(app) as client:

        assert 'id="anomaly-monitor"' in client.get("/").text

        assert client.get(
            "/static/js/anomalies.js"
        ).status_code == 200
