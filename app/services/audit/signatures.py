import base64
import hashlib
import os

from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature

from cryptography.hazmat.primitives import serialization

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from psycopg.rows import dict_row

from app.core.database import connect
from app.core.security import audit

from app.services.audit.evidence import (
    canonical_bytes,
    evidence_digest,
    get_evidence,
)


KEY_DIRECTORY = Path("/run/audit-signing")

PRIVATE_KEY = KEY_DIRECTORY / "private.pem"

ALGORITHM = "Ed25519"

DOMAIN = "CARBON-ASSURANCE-EVIDENCE-V1"


def initialize_key():

    if PRIVATE_KEY.exists():
        return load_private_key()

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute(
                "SELECT COUNT(*) FROM evidence_signatures"
            )

            if cur.fetchone()[0]:
                raise RuntimeError(
                    "Existing signatures require the original signing key"
                )

    key = Ed25519PrivateKey.generate()

    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )

    descriptor = os.open(
        PRIVATE_KEY,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )

    with os.fdopen(descriptor, "wb") as handle:
        handle.write(pem)
        handle.flush()
        os.fsync(handle.fileno())

    return key


def load_private_key():

    if PRIVATE_KEY.stat().st_mode & 0o077:
        raise RuntimeError("Signing key permissions are unsafe")

    key = serialization.load_pem_private_key(
        PRIVATE_KEY.read_bytes(),
        password=None,
    )

    if not isinstance(key, Ed25519PrivateKey):
        raise RuntimeError("Invalid signing key type")

    return key


def public_key_pem(key):

    return key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )


def key_identifier(key):

    raw = key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )

    return hashlib.sha256(raw).hexdigest()


def signed_message(snapshot, metadata):

    return canonical_bytes({
        "domain": DOMAIN,
        "snapshot_id": snapshot["id"],
        "period_id": snapshot["period_id"],
        "content_sha256": snapshot["content_sha256"],
        "algorithm": metadata["algorithm"],
        "key_id": metadata["key_id"],
        "signed_by": metadata["signed_by"],
        "signed_at": metadata["signed_at"],
    })


def create_package(snapshot, actor_id, private_key):

    if evidence_digest(snapshot["evidence"]) != (
        snapshot["content_sha256"]
    ):
        raise ValueError("Evidence integrity check failed")

    metadata = {
        "algorithm": ALGORITHM,
        "key_id": key_identifier(private_key.public_key()),
        "signed_by": actor_id,
        "signed_at": datetime.now(timezone.utc).isoformat(),
    }

    signature = private_key.sign(
        signed_message(snapshot, metadata)
    )

    metadata["signature"] = (
        base64.b64encode(signature).decode("ascii")
    )

    return {
        "snapshot": snapshot,
        "signature": metadata,
    }


def verify_package(package, public_key):

    result = {
        "hash_valid": False,
        "signature_valid": False,
        "trusted_key_valid": False,
        "verified": False,
    }

    try:

        snapshot = package["snapshot"]
        metadata = package["signature"]

        result["hash_valid"] = (
            evidence_digest(snapshot["evidence"])
            == snapshot["content_sha256"]
        )

        result["trusted_key_valid"] = (
            metadata["algorithm"] == ALGORITHM
            and metadata["key_id"] == key_identifier(public_key)
        )

        if not result["trusted_key_valid"]:
            return result

        if snapshot["evidence"]["period"]["id"] != (
            snapshot["period_id"]
        ):
            return result

        signature = base64.b64decode(
            metadata["signature"],
            validate=True,
        )

        public_key.verify(
            signature,
            signed_message(snapshot, metadata),
        )

        result["signature_valid"] = True

        result["verified"] = all([
            result["hash_valid"],
            result["signature_valid"],
            result["trusted_key_valid"],
        ])

    except (
        InvalidSignature,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ):
        pass

    return result


def get_signed_package(period_id, snapshot_id):

    snapshot = get_evidence(period_id, snapshot_id)

    if snapshot is None:
        return None

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT algorithm, key_id,
                       signature, signed_by, signed_at
                FROM evidence_signatures
                WHERE snapshot_id = %s
            """, (snapshot_id,))

            metadata = cur.fetchone()

    if metadata is None:
        return None

    metadata["signed_at"] = (
        metadata["signed_at"]
        .astimezone(timezone.utc)
        .isoformat()
    )

    return {
        "snapshot": snapshot,
        "signature": metadata,
    }


def sign_snapshot(period_id, snapshot_id, actor_id):

    snapshot = get_evidence(period_id, snapshot_id)

    if snapshot is None:
        raise LookupError("Evidence snapshot not found")

    key = load_private_key()

    package = create_package(snapshot, actor_id, key)

    metadata = package["signature"]

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                INSERT INTO evidence_signatures (
                    snapshot_id,
                    algorithm,
                    key_id,
                    signature,
                    signed_by,
                    signed_at
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (snapshot_id) DO NOTHING
            """, (
                snapshot_id,
                metadata["algorithm"],
                metadata["key_id"],
                metadata["signature"],
                metadata["signed_by"],
                metadata["signed_at"],
            ))

            if cur.rowcount == 1:

                audit(
                    cur,
                    actor_id,
                    "evidence_snapshot_signed",
                    snapshot_id,
                    "success",
                )

    package = get_signed_package(period_id, snapshot_id)

    verification = verify_package(
        package,
        key.public_key(),
    )

    if not verification["verified"]:
        raise ValueError("Stored signature verification failed")

    return {
        "package": package,
        "verification": verification,
        "independently_assured": False,
    }


if __name__ == "__main__":

    key = initialize_key()

    print("PASS: Ed25519 signing key available")

    print(
        "Public key fingerprint:",
        key_identifier(key.public_key()),
    )
