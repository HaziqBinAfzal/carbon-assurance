"""Cryptographic evidence integrity functions."""

import hashlib
import hmac


def evidence_digest(content: bytes) -> str:
    if not isinstance(content, bytes) or not content:
        raise ValueError("Evidence must contain bytes")

    return hashlib.sha256(content).hexdigest()


def verify_integrity(content: bytes, expected: str) -> bool:
    return hmac.compare_digest(
        evidence_digest(content),
        expected.strip(),
    )
