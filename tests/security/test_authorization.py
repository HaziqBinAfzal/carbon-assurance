import secrets

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import connect
from app.core.security import hash_password


@pytest.fixture
def role_client():
    accounts = []

    def create(role):
        username = "rbac-" + secrets.token_hex(8)
        password = secrets.token_urlsafe(20)

        with connect() as connection:
            connection.execute("""
                INSERT INTO users (
                    id, username, display_name,
                    password_hash, role
                )
                VALUES (%s, %s, %s, %s, %s)
            """, (
                username,
                username,
                "RBAC Test Account",
                hash_password(password),
                role,
            ))

            if role == "auditor":
                connection.execute("""
                    INSERT INTO period_access
                        (user_id, period_id)
                    VALUES (%s, '2026-11')
                """, (username,))

        client = TestClient(app)

        accounts.append((username, client))

        response = client.post(
            "/api/auth/login",
            json={
                "username": username,
                "password": password,
            },
        )

        assert response.status_code == 200

        return client, username

    yield create

    for username, client in accounts:
        client.close()

        with connect() as connection:
            connection.execute("""
                DELETE FROM period_access
                WHERE user_id = %s
            """, (username,))

            connection.execute("""
                DELETE FROM users
                WHERE id = %s
            """, (username,))


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/companies"),
    ("GET", "/api/periods"),
    ("GET", "/api/factors"),
    ("GET", "/api/periods/2026-11/evidence"),
    ("GET", "/api/periods/2026-11/inventory"),
    ("GET", "/api/periods/2026-11/findings"),
    ("POST", "/api/periods/2026-11/analyze"),
])
def test_anonymous_business_access(method, path):
    with TestClient(app) as client:
        assert client.request(
            method, path
        ).status_code == 401


@pytest.mark.parametrize("role", [
    "sustainability", "verifier"
])
def test_internal_period_access(role_client, role):
    client, _ = role_client(role)

    assert {"2026-10", "2026-11"}.issubset(
        {p["id"] for p in client.get("/api/periods").json()}
    )

    assert client.get(
        "/api/periods/2026-10/inventory"
    ).status_code == 200

    assert client.get(
        "/api/periods/2026-11/inventory"
    ).status_code == 200


def test_auditor_period_listing(role_client):
    client, _ = role_client("auditor")

    periods = client.get("/api/periods").json()

    assert [p["id"] for p in periods] == ["2026-11"]


@pytest.mark.parametrize("resource", [
    "inventory", "evidence", "findings"
])
def test_auditor_assigned_period(role_client, resource):
    client, _ = role_client("auditor")

    assert client.get(
        f"/api/periods/2026-11/{resource}"
    ).status_code == 200


@pytest.mark.parametrize("resource", [
    "inventory", "evidence", "findings"
])
def test_auditor_unassigned_period(role_client, resource):
    client, _ = role_client("auditor")

    assert client.get(
        f"/api/periods/2026-10/{resource}"
    ).status_code == 403


@pytest.mark.parametrize("role,expected", [
    ("sustainability", 200),
    ("verifier", 403),
    ("auditor", 403),
])
def test_analysis_permissions(role_client, role, expected):
    client, _ = role_client(role)

    assert client.post(
        "/api/periods/2026-11/analyze"
    ).status_code == expected


def test_embedded_baseline_restriction(role_client):
    client, _ = role_client("auditor")

    findings = client.get(
        "/api/periods/2026-11/findings"
    ).json()

    assert findings

    for finding in findings:
        details = finding["details"]

        assert details["baseline_evidence"] == []
        assert details["baseline_tco2e"] is None
        assert details["actual_change_pct"] is None
        assert details["discrepancy_pp"] is None
        assert details["baseline_restricted"] is True


def test_claim_baseline_access_indicator(role_client):
    client, _ = role_client("auditor")

    evidence = client.get(
        "/api/periods/2026-11/evidence"
    ).json()

    assert evidence["claims"][0]["baseline_accessible"] is False


def test_denied_access_is_logged(role_client):
    client, username = role_client("auditor")

    assert client.get(
        "/api/periods/2026-10/inventory"
    ).status_code == 403

    with connect() as connection:
        event = connection.execute("""
            SELECT event_type, resource, outcome
            FROM audit_events
            WHERE actor_id = %s
            AND event_type = 'access_denied'
            ORDER BY id DESC
            LIMIT 1
        """, (username,)).fetchone()

    assert event == (
        "access_denied",
        "period:2026-10",
        "denied",
    )


def test_foreign_origin_analysis(role_client):
    client, _ = role_client("sustainability")

    assert client.post(
        "/api/periods/2026-11/analyze",
        headers={"Origin": "https://untrusted.example"}
    ).status_code == 403


def test_sensitive_response_cache(role_client):
    client, _ = role_client("sustainability")

    response = client.get("/api/periods")

    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-frame-options"] == "DENY"


def test_revoked_assignment(role_client):
    client, username = role_client("auditor")

    with connect() as connection:
        connection.execute("""
            DELETE FROM period_access
            WHERE user_id = %s
        """, (username,))

    assert client.get("/api/periods").json() == []

    assert client.get(
        "/api/periods/2026-11/inventory"
    ).status_code == 403
