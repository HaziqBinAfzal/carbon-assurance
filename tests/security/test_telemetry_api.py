from fastapi.testclient import TestClient

from app.main import app
from app.core.database import connect

from test_authorization import role_client


def live_period():

    with connect() as connection:
        row = connection.execute("""
            SELECT period_id
            FROM telemetry_events
            ORDER BY event_timestamp DESC
            LIMIT 1
        """).fetchone()

    assert row is not None

    return row[0]


def test_anonymous_telemetry():

    with TestClient(app) as client:

        assert client.get(
            "/api/periods/2026-11/telemetry"
        ).status_code == 401


def test_live_telemetry(role_client):

    client, _ = role_client("sustainability")

    response = client.get(
        f"/api/periods/{live_period()}/telemetry"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["simulated"] is True
    assert data["statistics"]["events"] > 0

    assert {
        meter["meter_id"]
        for meter in data["meters"]
    } == {
        "ELECTRICITY-001",
        "FUEL-001"
    }

    assert data["statistics"]["events"] == (
        data["statistics"]["synchronized"]
        + data["statistics"]["pending"]
    )


def test_historical_telemetry(role_client):

    client, _ = role_client("sustainability")

    data = client.get(
        "/api/periods/2026-11/telemetry"
    ).json()

    assert data["meters"] == []
    assert data["statistics"]["events"] == 0


def test_auditor_unassigned_telemetry(role_client):

    client, _ = role_client("auditor")

    assert client.get(
        f"/api/periods/{live_period()}/telemetry"
    ).status_code == 403


def test_auditor_assigned_telemetry(role_client):

    client, _ = role_client("auditor")

    response = client.get(
        "/api/periods/2026-11/telemetry"
    )

    assert response.status_code == 200
    assert response.json()["rejections_last_24h"] is None


def test_verifier_telemetry(role_client):

    client, _ = role_client("verifier")

    response = client.get(
        f"/api/periods/{live_period()}/telemetry"
    )

    assert response.status_code == 200
    assert response.json()["rejections_last_24h"] is None


def test_telemetry_interface():

    with TestClient(app) as client:

        assert 'id="telemetry"' in client.get("/").text

        assert client.get(
            "/static/js/telemetry.js"
        ).status_code == 200
