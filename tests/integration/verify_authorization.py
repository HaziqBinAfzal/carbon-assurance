import json
import secrets
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import psycopg

from app.core.config import settings
from app.core.security import hash_password, hash_token


BASE = "http://127.0.0.1:8000"


def request(path, method="GET", payload=None, token=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = Request(
        BASE + path,
        method=method,
        headers=headers,
        data=json.dumps(payload).encode()
        if payload is not None else None,
    )

    try:
        with urlopen(req, timeout=15) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def main():
    suffix = secrets.token_hex(8)
    password = secrets.token_urlsafe(24)
    accounts = {}
    user_ids = []

    with psycopg.connect(
        settings.database_url,
        autocommit=True,
    ) as connection:

        with connection.cursor() as cursor:
            try:
                for role in ("administrator", "auditor"):
                    email = f"test-{role}-{suffix}@example.invalid"

                    cursor.execute("""
                        INSERT INTO assurance.users
                            (email, password_hash, full_name, role)
                        VALUES (%s, %s, %s, %s)
                        RETURNING id
                    """, (
                        email,
                        hash_password(password),
                        "Integration Test Account",
                        role,
                    ))

                    user_ids.append(cursor.fetchone()[0])

                    status, result = request(
                        "/api/auth/login",
                        "POST",
                        {"email": email, "password": password},
                    )

                    assert status == 200
                    accounts[role] = result["access_token"]

                endpoint = "/api/administration/identity-summary"

                status, _ = request(endpoint)
                assert status == 401
                print("[PASS] Anonymous administrative access denied")

                status, result = request(
                    endpoint,
                    token=accounts["administrator"],
                )

                assert status == 200
                assert "users_by_role" in result
                print("[PASS] Administrator access permitted")

                status, _ = request(
                    endpoint,
                    token=accounts["auditor"],
                )

                assert status == 403
                print("[PASS] Auditor administrative access denied")

                cursor.execute("""
                    UPDATE assurance.sessions
                    SET created_at = NOW() - INTERVAL '2 hours',
                        expires_at = NOW() - INTERVAL '1 hour'
                    WHERE token_hash = %s
                """, (hash_token(accounts["administrator"]),))

                status, _ = request(
                    "/api/auth/me",
                    token=accounts["administrator"],
                )

                assert status == 401
                print("[PASS] Expired session rejected")

                cursor.execute("""
                    UPDATE assurance.users
                    SET is_active = FALSE
                    WHERE id = %s
                """, (user_ids[1],))

                status, _ = request(
                    "/api/auth/me",
                    token=accounts["auditor"],
                )

                assert status == 401
                print("[PASS] Disabled account access rejected")

            finally:
                for user_id in user_ids:
                    cursor.execute("""
                        UPDATE assurance.sessions
                        SET revoked_at = NOW()
                        WHERE user_id = %s
                          AND revoked_at IS NULL
                    """, (user_id,))

                    cursor.execute("""
                        UPDATE assurance.users
                        SET is_active = FALSE
                        WHERE id = %s
                    """, (user_id,))

                print("[DONE] Temporary test accounts disabled")

    print("[PASS] All five authorization checks completed")


if __name__ == "__main__":
    main()
