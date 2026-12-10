import secrets

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import connect
from app.core.security import hash_password


@pytest.fixture
def authorized_client():
    username = "integration-" + secrets.token_hex(8)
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
            "Integration Test Account",
            hash_password(password),
            "sustainability",
        ))

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/auth/login",
                json={
                    "username": username,
                    "password": password,
                },
            )

            assert response.status_code == 200
            yield client

    finally:
        with connect() as connection:
            connection.execute(
                "DELETE FROM users WHERE id = %s",
                (username,)
            )
