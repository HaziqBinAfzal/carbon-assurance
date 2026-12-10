from fastapi.testclient import TestClient

from app.main import app
from app.core.database import connect

from app.services.analytics.benchmark_service import (
    assess_period,
)

from test_authorization import role_client


PATH = "/api/periods/2026-11/benchmarks"


def test_anonymous_benchmark():

    with TestClient(app) as client:

        assert client.get(PATH).status_code == 401


def test_benchmark_result(role_client):

    client, _ = role_client("sustainability")

    response = client.get(PATH)

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "assessed"
    assert data["assessment"]["peer_count"] == 30
    assert data["assessment"]["company_intensity"] == 0.31
    assert data["simulated"] is True
    assert data["evidence"]["excluded_scope3"] is True

    assert {
        row["scope"]
        for row in data["evidence"]["accounting_records"]
    } == {1, 2}


def test_auditor_allowed_benchmark(role_client):

    client, _ = role_client("auditor")

    assert client.get(PATH).status_code == 200


def test_auditor_restricted_benchmark(role_client):

    client, _ = role_client("auditor")

    assert client.get(
        "/api/periods/2026-10/benchmarks"
    ).status_code == 403


def test_verifier_benchmark(role_client):

    client, _ = role_client("verifier")

    assert client.get(PATH).status_code == 200


def test_missing_same_period_peers(role_client):

    client, _ = role_client("sustainability")

    response = client.get(
        "/api/periods/2026-10/benchmarks"
    )

    assert response.status_code == 200

    assert response.json()["status"] == "insufficient_evidence"


def test_idempotent_benchmark():

    first = assess_period("2026-11", persist=True)
    second = assess_period("2026-11", persist=True)

    assert first["assessment_id"] == second["assessment_id"]

    with connect() as connection:

        count = connection.execute("""
            SELECT COUNT(*)
            FROM benchmark_assessments
            WHERE id = %s
        """, (first["assessment_id"],)).fetchone()[0]

    assert count == 1


def test_benchmark_frontend():

    with TestClient(app) as client:

        assert 'id="benchmark-monitor"' in client.get("/").text

        assert client.get(
            "/static/js/benchmarks.js"
        ).status_code == 200
