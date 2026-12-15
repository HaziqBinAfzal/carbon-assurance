"""Digest-bound human review of signed evidence."""

import re

from app.services.audit.signatures import verify_package


DECISIONS = frozenset({
    "REVIEWED",
    "CORRECTIONS_REQUIRED",
    "INSUFFICIENT_EVIDENCE",
})


def validate_decision(decision, rationale, digest):
    if decision not in DECISIONS:
        raise ValueError("Unsupported review decision")

    if not isinstance(rationale, str):
        raise ValueError("Review rationale required")

    rationale = rationale.strip()

    if not 20 <= len(rationale) <= 4000:
        raise ValueError("Rationale must contain 20-4000 characters")

    if "\x00" in rationale:
        raise ValueError("Invalid rationale")

    if not isinstance(digest, str) or not re.fullmatch(
        r"[a-f0-9]{64}", digest
    ):
        raise ValueError("Invalid evidence digest")

    return rationale


def inspect_package(package, key):
    verification = verify_package(package, key)
    snapshot = package["snapshot"]
    evidence = snapshot["evidence"]
    signature = package["signature"]

    return {
        "snapshot_id": snapshot["id"],
        "period_id": snapshot["period_id"],
        "content_sha256": snapshot["content_sha256"],
        "collected_by": snapshot.get("collected_by"),
        "signed_by": signature["signed_by"],
        "signed_at": signature["signed_at"],
        "key_id": signature["key_id"],
        "verification": verification,
        "emissions": evidence.get("emissions", {}),
        "evidence_counts": {
            name: len(evidence.get(name, []))
            for name in (
                "activity_records",
                "telemetry_events",
                "scope3_estimates",
                "findings",
                "telemetry_assessments",
            )
        },
        "limitations": evidence.get("limitations", []),
        "independent_assurance": "NOT_GRANTED",
        "source_authenticity": "NOT_VERIFIED",
        "legal_compliance": "NOT_DETERMINED",
    }


def authorize_decision(package, key, reviewer, digest):
    if reviewer["role"] != "auditor":
        raise PermissionError("Auditor role required")

    snapshot = package["snapshot"]
    signature = package["signature"]

    if reviewer["id"] in {
        snapshot.get("collected_by"),
        signature["signed_by"],
    }:
        raise PermissionError("Self-review prohibited")

    if digest != snapshot["content_sha256"]:
        raise ValueError("Evidence digest mismatch")

    if not verify_package(package, key)["verified"]:
        raise ValueError("Evidence integrity verification failed")

    return True
