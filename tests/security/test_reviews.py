from fastapi.testclient import TestClient

from app.main import app
from app.core.database import connect

from test_authorization import role_client


def finding_id():
    with connect() as connection:
        return connection.execute("""
            SELECT id FROM findings
            WHERE period_id = '2026-11'
            ORDER BY id
            LIMIT 1
        """).fetchone()[0]


def test_login_page():
    with TestClient(app) as client:
        response = client.get("/login")

        assert response.status_code == 200
        assert 'id="login-form"' in response.text
        assert 'type="password"' in response.text


def test_login_resources():
    with TestClient(app) as client:
        assert client.get(
            "/static/css/login.css"
        ).status_code == 200

        assert client.get(
            "/static/js/login.js"
        ).status_code == 200


def test_anonymous_review():
    with TestClient(app) as client:
        path = f"/api/findings/{finding_id()}/notes"

        assert client.get(path).status_code == 401
        assert client.post(
            path,
            json={"note": "Unauthorized review attempt"}
        ).status_code == 401


def test_sustainability_review(role_client):
    client, username = role_client("sustainability")
    path = f"/api/findings/{finding_id()}/notes"

    try:
        response = client.post(
            path,
            json={
                "note": "Automated test: investigate source meter data."
            }
        )

        assert response.status_code == 201

        note_id = response.json()["id"]

        assert any(
            note["id"] == note_id
            for note in client.get(path).json()
        )

        with connect() as connection:
            count = connection.execute("""
                SELECT COUNT(*) FROM audit_events
                WHERE actor_id = %s
                AND event_type = 'review_note_added'
            """, (username,)).fetchone()[0]

        assert count == 1

    finally:
        with connect() as connection:
            connection.execute("""
                DELETE FROM review_notes
                WHERE actor_id = %s
            """, (username,))


def test_verifier_read_only(role_client):
    client, _ = role_client("verifier")
    path = f"/api/findings/{finding_id()}/notes"

    assert client.get(path).status_code == 200

    assert client.post(
        path,
        json={"note": "Verifier cannot modify internal review."}
    ).status_code == 403


def test_auditor_internal_note_restriction(role_client):
    client, _ = role_client("auditor")
    path = f"/api/findings/{finding_id()}/notes"

    assert client.get(path).status_code == 403

    assert client.post(
        path,
        json={"note": "Unauthorized internal review attempt."}
    ).status_code == 403


def test_invalid_note(role_client):
    client, _ = role_client("sustainability")

    assert client.post(
        f"/api/findings/{finding_id()}/notes",
        json={"note": "short"}
    ).status_code == 422


def test_review_foreign_origin(role_client):
    client, _ = role_client("sustainability")

    assert client.post(
        f"/api/findings/{finding_id()}/notes",
        json={"note": "Foreign origin review attempt"},
        headers={"Origin": "https://untrusted.example"}
    ).status_code == 403


def test_workspace_identity_controls():
    with TestClient(app) as client:
        response = client.get("/")

        assert 'id="logout"' in response.text
        assert 'id="user-name"' in response.text
