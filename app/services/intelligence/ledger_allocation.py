"""Read-only carbon credit allocation reconciliation."""

from app.services.intelligence.ledger_adapter import (
    HASH_PATTERN,
    REGISTRIES,
    fingerprint,
    require,
    validate_credit,
    validate_credit_id,
)


def inspect_allocation(credit, verification, inventory, policy):
    require(isinstance(credit, dict), "Invalid credit")
    validate_credit(credit, credit.get("id"))

    require(
        isinstance(verification, dict)
        and isinstance(inventory, list)
        and isinstance(policy, dict),
        "Invalid allocation evidence",
    )

    require(
        policy.get("id") == credit.get("verificationPolicyId")
        and bool(policy.get("id"))
        and policy.get("independentRegistryRequired") is True
        and policy.get("evidenceHashRequired") is True
        and policy.get("simulated") is True
        and policy.get("externallyCertified") is False,
        "Invalid verification policy",
    )

    verifier = verification.get("verifierMSP")

    require(
        verifier in REGISTRIES
        and verifier != credit["originRegistry"]
        and verifier == credit.get("verifierMSP"),
        "Independent verifier mismatch",
    )

    require(
        verification.get("policyId") == policy["id"]
        and verification.get("projectId") == credit["projectId"]
        and verification.get("issuerMSP") == credit["originRegistry"]
        and verification.get("evidenceHash") == credit["evidenceHash"]
        and verification.get("vintage") == credit["vintage"]
        and verification.get("status") == "APPROVED"
        and verification.get("simulated") is True,
        "Verification evidence mismatch",
    )

    txid = verification.get("transactionId")

    require(
        isinstance(txid, str)
        and HASH_PATTERN.fullmatch(txid)
        and txid == credit.get("verificationTxId"),
        "Verification transaction mismatch",
    )

    approved = verification.get("approvedQuantityKg")
    issued = verification.get("issuedQuantityKg")
    maximum = policy.get("maximumQuantityKg")
    minimum_vintage = policy.get("minimumVintage")
    maximum_vintage = policy.get("maximumVintage")

    require(
        type(maximum) is int
        and 0 < maximum <= 1000000000
        and type(minimum_vintage) is int
        and type(maximum_vintage) is int
        and minimum_vintage <= credit["vintage"] <= maximum_vintage,
        "Invalid policy limits",
    )

    require(
        type(approved) is int
        and type(issued) is int
        and 0 < approved <= maximum
        and 0 <= issued <= approved,
        "Invalid allocation quantities",
    )

    require(
        0 < len(inventory) <= 10000,
        "Invalid inventory size",
    )

    seen = set()
    associated = []

    for record in inventory:
        require(isinstance(record, dict), "Invalid inventory record")

        record_id = validate_credit_id(record.get("id"))
        validate_credit(record, record_id)

        require(
            record_id not in seen,
            "Duplicate credit identifier",
        )

        seen.add(record_id)

        same_origin = (
            record["projectId"] == credit["projectId"]
            and record["vintage"] == credit["vintage"]
        )

        same_verification = (
            record.get("verificationTxId") == txid
        )

        if not same_origin and not same_verification:
            continue

        require(
            same_origin
            and same_verification
            and record["originRegistry"] == credit["originRegistry"]
            and record["evidenceHash"] == credit["evidenceHash"]
            and record.get("verificationPolicyId") == policy["id"]
            and record.get("verifierMSP") == verifier,
            "Conflicting origin or verification allocation",
        )

        associated.append(record)

    require(
        any(record == credit for record in associated),
        "Inspected credit missing from inventory",
    )

    total = sum(
        record["quantityKgCO2e"]
        for record in associated
    )

    require(
        total == issued and total <= approved,
        "Issued allocation does not reconcile",
    )

    active = sum(
        record["quantityKgCO2e"]
        for record in associated
        if record["status"] == "ACTIVE"
    )

    retired = sum(
        record["quantityKgCO2e"]
        for record in associated
        if record["status"] == "RETIRED"
    )

    return {
        "status": "reconciled",
        "policy_id": policy["id"],
        "issuer": credit["originRegistry"],
        "verifier": verifier,
        "approved_quantity_kg": approved,
        "issued_quantity_kg": issued,
        "remaining_quantity_kg": approved - total,
        "active_quantity_kg": active,
        "retired_quantity_kg": retired,
        "associated_credit_ids": sorted(
            record["id"] for record in associated
        ),
        "verification_sha256": fingerprint(verification),
        "policy_sha256": fingerprint(policy),
        "within_approved_allocation": True,
        "external_double_counting": "not_determined",
        "externally_certified": False,
        "simulated": True,
    }
