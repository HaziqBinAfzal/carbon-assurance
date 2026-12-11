"""Read-only cryptographic evidence assurance."""

import csv
import hashlib
import io
import os
import re

from pathlib import Path
from time import perf_counter

from cryptography.hazmat.primitives.serialization import (
    load_pem_public_key,
)
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PublicKey,
)

from app.services.audit.signatures import (
    get_signed_package,
    key_identifier,
    verify_package,
)

WORKFLOW_ID = "evidence_assurance_review"

PUBLIC_KEY_PATH = Path("/run/assurance-trust/public.pem")


def validate_assurance_csv(raw: bytes) -> dict:
    if not isinstance(raw, bytes):
        raise ValueError("Evidence must contain bytes")

    if not 1 <= len(raw) <= 4096:
        raise ValueError("Invalid assurance request size")

    try:
        rows = list(csv.reader(
            io.StringIO(
                raw.decode("utf-8-sig"),
                newline="",
            ),
            strict=True,
        ))
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("Invalid assurance CSV") from exc

    if (
        len(rows) != 2
        or rows[0] != ["period_id", "snapshot_id"]
        or len(rows[1]) != 2
    ):
        raise ValueError(
            "Expected period_id and snapshot_id"
        )

    period_id, snapshot_id = rows[1]

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}",
        period_id,
    ):
        raise ValueError("Invalid reporting period")

    if not re.fullmatch(
        r"EVD-[a-f0-9]{64}",
        snapshot_id,
    ):
        raise ValueError("Invalid snapshot identifier")

    return {
        "period_id": period_id,
        "snapshot_id": snapshot_id,
    }


def load_trusted_public_key():
    expected = os.environ.get(
        "VERIDIAN_ASSURANCE_KEY_ID", ""
    )

    if not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError(
            "Trusted assurance identity not configured"
        )

    try:
        with PUBLIC_KEY_PATH.open("rb") as handle:
            pem = handle.read(4097)

        if len(pem) > 4096:
            raise ValueError("Invalid public key size")

        key = load_pem_public_key(pem)

    except (OSError, ValueError) as exc:
        raise ValueError(
            "Trusted public key unavailable or invalid"
        ) from exc

    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("Unexpected public key algorithm")

    if key_identifier(key) != expected:
        raise ValueError("Trusted key fingerprint mismatch")

    return key


def execute_assurance_csv(raw: bytes) -> dict:
    started = perf_counter()
    request = validate_assurance_csv(raw)
    trace = []

    def stage(name, status, detail, began):
        trace.append({
            "stage": name,
            "status": status,
            "result": detail,
            "duration_ms": round(
                (perf_counter() - began) * 1000, 3
            ),
        })

    stage(
        "schema_validation",
        "passed",
        request,
        started,
    )

    began = perf_counter()

    package = get_signed_package(
        request["period_id"],
        request["snapshot_id"],
    )

    if package is None:
        raise ValueError("Signed evidence not found")

    snapshot = package["snapshot"]

    if (
        snapshot["id"] != request["snapshot_id"]
        or snapshot["period_id"] != request["period_id"]
    ):
        raise ValueError("Evidence reference mismatch")

    stage(
        "evidence_retrieval",
        "completed",
        request,
        began,
    )

    began = perf_counter()

    public_key = load_trusted_public_key()
    verification = verify_package(package, public_key)

    stage(
        "cryptographic_verification",
        "passed" if verification["verified"] else "flagged",
        verification,
        began,
    )

    began = perf_counter()

    stage(
        "independent_assurance",
        "pending",
        {
            "independent_assurance": "not_granted",
            "source_authenticity": "not_verified",
            "human_review_required": True,
        },
        began,
    )

    return {
        "schema_version": "veridian-assurance-v1",
        "workflow": WORKFLOW_ID,
        "status": (
            "integrity_verified"
            if verification["verified"]
            else "integrity_failed"
        ),
        **request,
        "request_sha256": hashlib.sha256(raw).hexdigest(),
        "content_sha256": snapshot["content_sha256"],
        "algorithm": "Ed25519",
        "trusted_key_id": key_identifier(public_key),
        "verification": verification,
        "eligible_for_integrity_checked_export": (
            verification["verified"]
        ),
        "independent_assurance": "not_granted",
        "source_authenticity": "not_verified",
        "regulatory_compliance": "not_determined",
        "human_review_required": True,
        "evidence_mutated": False,
        "signature_created": False,
        "execution_trace": trace,
        "duration_ms": round(
            (perf_counter() - started) * 1000, 3
        ),
    }


def summarize_assurance(result: dict) -> str:
    if result["verification"]["verified"]:
        finding = (
            "Evidence hash, digital signature and "
            "trusted signing identity verified."
        )
    else:
        finding = (
            "Evidence integrity verification failed. "
            "The package must not be released as verified."
        )

    return (
        f"Evidence snapshot {result['snapshot_id']} "
        f"for period {result['period_id']} reviewed. "
        + finding
        + " Independent third-party assurance has not "
          "been granted. Human review remains required. "
          "No evidence or signature was modified."
    )
