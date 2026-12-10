import hashlib
import hmac
import secrets

from fastapi import HTTPException, Request
from psycopg.rows import dict_row

from app.core.database import connect


def hash_password(password):
    salt = secrets.token_bytes(16)

    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )

    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    try:
        algorithm, salt, expected = stored.split("$")

        if algorithm != "scrypt":
            return False

        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt),
            n=16384,
            r=8,
            p=1,
            dklen=32,
        )

        return hmac.compare_digest(
            actual,
            bytes.fromhex(expected)
        )

    except (ValueError, TypeError):
        return False


def token_fingerprint(token):
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def audit(cursor, actor, event, resource, outcome):
    cursor.execute("""
        INSERT INTO audit_events
            (actor_id, event_type, resource, outcome)
        VALUES (%s, %s, %s, %s)
    """, (actor, event, resource, outcome))


def current_user(request: Request):
    token = request.cookies.get("carbon_session")

    if not token:
        raise HTTPException(401, "Authentication required")

    with connect() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute("""
                SELECT
                    u.id,
                    u.username,
                    u.display_name,
                    u.role
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = %s
                AND s.expires_at > NOW()
                AND u.active = TRUE
            """, (token_fingerprint(token),))

            user = cursor.fetchone()

    if not user:
        raise HTTPException(
            401, "Invalid or expired session"
        )

    return user
