"""Read-only assessment of simulated Fabric carbon credits."""

import hashlib
import json
import re
from time import perf_counter

from app.services.blockchain.gateway import gateway_get


WORKFLOW_ID = "carbon_credit_inspection"

ID_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9_-]{2,79}")
HASH_PATTERN = re.compile(r"[a-f0-9]{64}")

REGISTRIES = frozenset({"Org1MSP", "Org2MSP"})
STATUSES = frozenset({"ACTIVE", "RETIRED"})


class LedgerAssessmentError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise LedgerAssessmentError(message)


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def fingerprint(value):
    return hashlib.sha256(
        canonical(value).encode("utf-8")
    ).hexdigest()


def validate_credit_id(value):
    require(
        isinstance(value, str)
        and ID_PATTERN.fullmatch(value),
        "Invalid carbon credit identifier",
    )
    return value


def validate_credit(record, credit_id):
    require(isinstance(record, dict), "Invalid credit record")

    require(
        record.get("id") == credit_id,
        "Credit identifier mismatch",
    )

    validate_credit_id(record.get("projectId"))

    require(
        record.get("originRegistry") in REGISTRIES,
        "Invalid origin registry",
    )

    require(
        record.get("ownerMSP") in REGISTRIES,
        "Invalid owner registry",
    )

    require(
        record.get("status") in STATUSES,
        "Invalid credit status",
    )

    quantity = record.get("quantityKgCO2e")

    require(
        type(quantity) is int
        and 0 < quantity <= 1000000000,
        "Invalid credit quantity",
    )

    vintage = record.get("vintage")

    require(
        type(vintage) is int
        and 2000 <= vintage <= 2100,
        "Invalid credit vintage",
    )

    digest = record.get("evidenceHash")

    require(
        isinstance(digest, str)
        and HASH_PATTERN.fullmatch(digest),
        "Invalid evidence hash",
    )

    require(
        record.get("simulated") is True,
        "Only simulated credits are supported",
    )

    txid = record.get("transactionId")

    require(
        isinstance(txid, str)
        and HASH_PATTERN.fullmatch(txid),
        "Invalid transaction identifier",
    )

    if record["status"] == "RETIRED":
        require(
            isinstance(record.get("retiredAt"), str)
            and bool(record["retiredAt"])
            and isinstance(record.get("retirementReason"), str)
            and bool(record["retirementReason"].strip()),
            "Incomplete retirement record",
        )
    else:
        require(
            record.get("retiredAt") == ""
            and record.get("retirementReason") == "",
            "Active credit contains retirement metadata",
        )

    return record


def read_consistent(path, expected_type):
    left = gateway_get(path, "org1")
    right = gateway_get(path, "org2")

    require(
        isinstance(left, expected_type)
        and isinstance(right, expected_type),
        "Unexpected gateway response",
    )

    require(
        canonical(left) == canonical(right),
        "Fabric organization responses disagree",
    )

    return left


def inspect_history(history, current):
    require(
        isinstance(history, list)
        and 0 < len(history) <= 10000,
        "Invalid or empty credit history",
    )

    events = []
    seen = set()
    previous = None

    immutable_fields = (
        "id",
        "projectId",
        "originRegistry",
        "quantityKgCO2e",
        "vintage",
        "evidenceHash",
        "issuedAt",
        "verificationPolicyId",
        "verifierMSP",
        "verificationTxId",
        "simulated",
    )

    for entry in reversed(history):
        require(
            isinstance(entry, dict)
            and entry.get("deleted") is False,
            "Unexpected deleted or malformed history record",
        )

        credit = validate_credit(
            entry.get("credit"),
            current["id"],
        )

        txid = entry.get("transactionId")

        require(
            txid == credit["transactionId"]
            and txid not in seen,
            "Invalid or repeated history transaction",
        )

        require(
            isinstance(entry.get("timestamp"), str)
            and entry["timestamp"] == credit.get("updatedAt"),
            "History timestamp mismatch",
        )

        seen.add(txid)

        require(
            all(
                credit.get(key) == current.get(key)
                for key in immutable_fields
            ),
            "Immutable credit attributes changed",
        )

        if previous is None:
            require(
                credit["status"] == "ACTIVE"
                and credit["ownerMSP"] == credit["originRegistry"],
                "Invalid issuance state",
            )
            operation = "ISSUANCE"

        else:
            require(
                previous["status"] != "RETIRED",
                "Credit changed after retirement",
            )

            if credit["status"] == "RETIRED":
                require(
                    credit["ownerMSP"] == previous["ownerMSP"],
                    "Ownership changed during retirement",
                )
                operation = "RETIREMENT"

            else:
                require(
                    credit["ownerMSP"] != previous["ownerMSP"],
                    "Unrecognized lifecycle transition",
                )
                operation = "TRANSFER"

        events.append({
            "operation": operation,
            "transaction_id": txid,
            "timestamp": entry["timestamp"],
            "owner": credit["ownerMSP"],
            "status": credit["status"],
        })

        previous = credit

    require(
        canonical(previous) == canonical(current),
        "Current credit does not match latest history",
    )

    return events


def inspect_origin(origin, credit):
    expected = hashlib.sha256(
        (
            f"CARBON-ORIGIN-V1|"
            f"{credit['projectId']}|{credit['vintage']}"
        ).encode("utf-8")
    ).hexdigest()

    require(
        origin.get("originId") == expected
        and origin.get("projectId") == credit["projectId"]
        and origin.get("vintage") == credit["vintage"]
        and origin.get("issuerMSP") == credit["originRegistry"]
        and origin.get("evidenceHash") == credit["evidenceHash"]
        and origin.get("simulated") is True,
        "Carbon origin mismatch",
    )

    return expected


def inspect_carbon_credit(credit_id):
    started = perf_counter()
    validate_credit_id(credit_id)

    credit = validate_credit(
        read_consistent(
            f"/v1/credits/{credit_id}",
            dict,
        ),
        credit_id,
    )

    history = read_consistent(
        f"/v1/credits/{credit_id}/history",
        list,
    )

    events = inspect_history(history, credit)

    origin = read_consistent(
        f"/v1/origins/{credit['projectId']}/{credit['vintage']}",
        dict,
    )

    origin_id = inspect_origin(origin, credit)

    return {
        "schema": "veridian-ledger-assessment-v1",
        "workflow": WORKFLOW_ID,
        "status": "inspection_completed",
        "credit_id": credit_id,
        "credit": credit,
        "lifecycle": events,
        "origin_id": origin_id,
        "peer_consistency": "matched",
        "lifecycle_integrity": "passed",
        "origin_integrity": "passed",
        "credit_sha256": fingerprint(credit),
        "history_sha256": fingerprint(history),
        "origin_sha256": fingerprint(origin),
        "verification_status": (
            "allocation_review_pending"
            if credit.get("verificationPolicyId")
            else "legacy_policy_missing"
        ),
        "simulated": True,
        "externally_certified": False,
        "external_double_counting": "not_determined",
        "independent_assurance": "not_granted",
        "regulatory_compliance": "not_determined",
        "ledger_mutated": False,
        "duration_ms": round(
            (perf_counter() - started) * 1000,
            3,
        ),
    }
