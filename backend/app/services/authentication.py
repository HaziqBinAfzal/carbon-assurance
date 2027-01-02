from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.config import settings
from app.core.security import (
    generate_session_token,
    hash_password,
    hash_token,
    verify_password,
)


SESSION_DURATION = timedelta(hours=8)

DUMMY_PASSWORD_HASH = hash_password(
    generate_session_token()
)


def record_security_event(
    cursor,
    actor_id,
    event_type,
    outcome,
    details=None,
):
    """Record an application security event."""

    cursor.execute(
        """
        INSERT INTO assurance.security_events
            (actor_id, event_type, outcome, details)
        VALUES (%s, %s, %s, %s)
        """,
        (
            actor_id,
            event_type,
            outcome,
            Jsonb(details or {}),
        ),
    )


def authenticate(email: str, password: str):
    """Validate credentials and create a persistent session."""

    email = email.strip().lower()

    with psycopg.connect(
        settings.database_url,
        row_factory=dict_row,
        connect_timeout=3,
    ) as connection:

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, email, full_name, role,
                       organization_id, password_hash,
                       is_active
                FROM assurance.users
                WHERE email = %s
                """,
                (email,),
            )

            user = cursor.fetchone()

            stored_hash = (
                user["password_hash"]
                if user
                else DUMMY_PASSWORD_HASH
            )

            valid = verify_password(password, stored_hash)

            if not user or not valid or not user["is_active"]:
                record_security_event(
                    cursor,
                    user["id"] if user else None,
                    "authentication.login",
                    "failure",
                )
                return None

            token = generate_session_token()

            expires_at = (
                datetime.now(timezone.utc)
                + SESSION_DURATION
            )

            cursor.execute(
                """
                INSERT INTO assurance.sessions
                    (token_hash, user_id, expires_at)
                VALUES (%s, %s, %s)
                """,
                (
                    hash_token(token),
                    user["id"],
                    expires_at,
                ),
            )

            record_security_event(
                cursor,
                user["id"],
                "authentication.login",
                "success",
            )

            return {
                "access_token": token,
                # Bearer identifies the authentication scheme, not a secret.
                "token_type": "bearer",  # nosec B105
                "expires_at": expires_at,
            }


def resolve_session(token: str):
    """Resolve a valid session to its current user."""

    with psycopg.connect(
        settings.database_url,
        row_factory=dict_row,
        connect_timeout=3,
    ) as connection:

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT u.id, u.email, u.full_name,
                       u.role, u.organization_id
                FROM assurance.sessions AS s
                JOIN assurance.users AS u
                    ON u.id = s.user_id
                WHERE s.token_hash = %s
                  AND s.revoked_at IS NULL
                  AND s.expires_at > NOW()
                  AND u.is_active = TRUE
                """,
                (hash_token(token),),
            )

            return cursor.fetchone()


def revoke_session(token: str) -> bool:
    """Revoke an existing session."""

    with psycopg.connect(
        settings.database_url,
        connect_timeout=3,
    ) as connection:

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE assurance.sessions
                SET revoked_at = NOW()
                WHERE token_hash = %s
                  AND revoked_at IS NULL
                  AND expires_at > NOW()
                RETURNING user_id
                """,
                (hash_token(token),),
            )

            result = cursor.fetchone()

            if result:
                record_security_event(
                    cursor,
                    result[0],
                    "authentication.logout",
                    "success",
                )

            return result is not None
