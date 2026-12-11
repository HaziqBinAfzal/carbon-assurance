"""Transactional validation of authenticated login sessions."""

import re

from app.core.security import token_fingerprint


FINGERPRINT_PATTERN = re.compile(r"^[a-f0-9]{64}$")


class LoginSessionRejected(Exception):
    """Login session is missing, invalid or revoked."""


def fingerprint_login(token):
    if (
        not isinstance(token, str)
        or not 1 <= len(token) <= 256
    ):
        raise LoginSessionRejected(
            "invalid_login_session"
        )

    return token_fingerprint(token)


def require_login_session(cur, owner_id, login_hash):
    """Validate and lock a live login session."""

    if (
        not isinstance(login_hash, str)
        or not FINGERPRINT_PATTERN.fullmatch(login_hash)
    ):
        raise LoginSessionRejected(
            "invalid_login_session"
        )

    cur.execute("""
        SELECT token_hash
        FROM sessions
        WHERE token_hash = %s
          AND user_id = %s
          AND expires_at > clock_timestamp()
        FOR SHARE
    """, (
        login_hash,
        owner_id,
    ))

    if cur.fetchone() is None:
        raise LoginSessionRejected(
            "invalid_or_revoked_login_session"
        )

    return login_hash
