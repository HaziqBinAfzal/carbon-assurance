import secrets

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import connect
from app.core.security import (
    hash_password,
    verify_password,
    token_fingerprint,
)


@pytest.fixture
def account():
    username = "test-" + secrets.token_hex(8)
    password = secrets.token_urlsafe(20)

    with connect() as connection:
        connection.execute("""
            INSERT INTO users
                (id, username, display_name,
                 password_hash, role)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            username,
            username,
            "Security Test Account",
            hash_password(password),
            "auditor",
        ))

    yield {
        "username": username,
        "password": password,
    }

    with connect() as connection:
        connection.execute(
            "DELETE FROM users WHERE id = %s",
            (username,)
        )


def test_password_hashing():
    password = "Local-test-password"
    first = hash_password(password)
    second = hash_password(password)

    assert first != second
    assert password not in first
    assert verify_password(password, first)
    assert not verify_password("incorrect", first)


def test_unauthenticated_identity():
    with TestClient(app) as client:
        assert client.get("/api/auth/me").status_code == 401


def test_valid_login(account):
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login", json=account
        )

        assert response.status_code == 200
        assert response.json()["role"] == "auditor"
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "SameSite=strict" in response.headers["set-cookie"]

        identity = client.get("/api/auth/me")
        assert identity.status_code == 200
        assert identity.json()["username"] == account["username"]


def test_invalid_password(account):
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login",
            json={
                "username": account["username"],
                "password": "wrong-password",
            }
        )

        assert response.status_code == 401
        assert client.get("/api/auth/me").status_code == 401


def test_unknown_user():
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login",
            json={
                "username": "nonexistent-test-account",
                "password": "wrong-password",
            }
        )

        assert response.status_code == 401
        assert response.json()["detail"] == \
            "Invalid username or password"


def test_hashed_session_storage(account):
    with TestClient(app) as client:
        assert client.post(
            "/api/auth/login", json=account
        ).status_code == 200

        token = client.cookies.get("carbon_session")

        with connect() as connection:
            stored = connection.execute("""
                SELECT token_hash FROM sessions
                WHERE user_id = %s
            """, (account["username"],)).fetchone()[0]

        assert stored != token
        assert stored == token_fingerprint(token)


def test_logout(account):
    with TestClient(app) as client:
        client.post("/api/auth/login", json=account)

        token = client.cookies.get("carbon_session")

        assert client.post(
            "/api/auth/logout"
        ).status_code == 200

        client.cookies.set("carbon_session", token)

        assert client.get("/api/auth/me").status_code == 401


def test_expired_session(account):
    with TestClient(app) as client:
        client.post("/api/auth/login", json=account)

        with connect() as connection:
            connection.execute("""
                UPDATE sessions
                SET expires_at = NOW() - INTERVAL '1 second'
                WHERE user_id = %s
            """, (account["username"],))

        assert client.get("/api/auth/me").status_code == 401


def test_disabled_account(account):
    with connect() as connection:
        connection.execute("""
            UPDATE users SET active = FALSE
            WHERE id = %s
        """, (account["username"],))

    with TestClient(app) as client:
        assert client.post(
            "/api/auth/login", json=account
        ).status_code == 401


def test_foreign_origin(account):
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/login",
            json=account,
            headers={"Origin": "https://untrusted.example"},
        )

        assert response.status_code == 403
