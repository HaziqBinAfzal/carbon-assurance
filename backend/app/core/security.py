import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import (
    VerificationError,
    InvalidHashError,
)


password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return password_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password without exposing its original value."""
    try:
        return password_hasher.verify(
            stored_hash,
            password,
        )
    except (VerificationError, InvalidHashError):
        return False


def generate_session_token() -> str:
    """Generate a cryptographically secure session token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Store only a SHA-256 digest of the session token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
