import argparse
import base64
import hashlib
import json

from pathlib import Path

from cryptography.hazmat.primitives import serialization

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PublicKey,
)


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def verify(package, public_key):

    snapshot = package["snapshot"]
    signature = package["signature"]

    if not isinstance(public_key, Ed25519PublicKey):
        raise ValueError("Unsupported public key")

    key_bytes = public_key.public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )

    fingerprint = hashlib.sha256(
        key_bytes
    ).hexdigest()

    if signature["algorithm"] != "Ed25519":
        raise ValueError("Unsupported signature algorithm")

    if signature["key_id"] != fingerprint:
        raise ValueError("Untrusted signing key")

    actual_hash = hashlib.sha256(
        canonical(snapshot["evidence"])
    ).hexdigest()

    if actual_hash != snapshot["content_sha256"]:
        raise ValueError("Evidence hash mismatch")

    if snapshot["evidence"]["period"]["id"] != snapshot["period_id"]:
        raise ValueError("Reporting period mismatch")

    message = canonical({
        "domain": "CARBON-ASSURANCE-EVIDENCE-V1",
        "snapshot_id": snapshot["id"],
        "period_id": snapshot["period_id"],
        "content_sha256": snapshot["content_sha256"],
        "algorithm": signature["algorithm"],
        "key_id": signature["key_id"],
        "signed_by": signature["signed_by"],
        "signed_at": signature["signed_at"],
    })

    public_key.verify(
        base64.b64decode(
            signature["signature"],
            validate=True,
        ),
        message,
    )

    return {
        "verified": True,
        "snapshot_id": snapshot["id"],
        "period_id": snapshot["period_id"],
        "sha256": actual_hash,
        "key_fingerprint": fingerprint,
        "independently_assured": False,
    }


def main():

    parser = argparse.ArgumentParser(
        description="Offline signed evidence verification"
    )

    parser.add_argument("evidence")
    parser.add_argument("trusted_public_key")

    args = parser.parse_args()

    try:

        package = json.loads(
            Path(args.evidence).read_text()
        )

        key = serialization.load_pem_public_key(
            Path(args.trusted_public_key).read_bytes()
        )

        print(json.dumps(
            verify(package, key),
            indent=2,
        ))

    except Exception as error:

        print(json.dumps({
            "verified": False,
            "error": str(error) or type(error).__name__,
        }, indent=2))

        raise SystemExit(1)


if __name__ == "__main__":
    main()
