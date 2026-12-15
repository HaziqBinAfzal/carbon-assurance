"""Evidence-bound, read-only carbon ledger inspection."""

import csv
import hashlib
import io

import json
from pathlib import Path

from app.services.blockchain.registry_reconciliation import reconcile

from time import perf_counter

from app.services.intelligence.ledger_adapter import (
    WORKFLOW_ID,
    canonical,
    inspect_carbon_credit,
    read_consistent,
    require,
    validate_credit_id,
)

from app.services.intelligence.ledger_allocation import (
    inspect_allocation,
)


def validate_ledger_csv(raw: bytes) -> dict:
    if not isinstance(raw, bytes):
        raise ValueError("Evidence must contain bytes")

    if not 0 < len(raw) <= 4096:
        raise ValueError("Invalid ledger request size")

    try:
        content = raw.decode("utf-8-sig")

        rows = list(csv.reader(
            io.StringIO(content, newline=""),
            strict=True,
        ))

    except (UnicodeError, csv.Error) as exc:
        raise ValueError("Invalid ledger request CSV") from exc

    if (
        len(rows) != 2
        or rows[0] != ["credit_id"]
        or len(rows[1]) != 1
    ):
        raise ValueError(
            "Expected one credit_id column and one record"
        )

    credit_id = validate_credit_id(rows[1][0])

    return {"credit_id": credit_id}


def execute_ledger_csv(raw: bytes) -> dict:
    started = perf_counter()

    request = validate_ledger_csv(raw)
    credit_id = request["credit_id"]

    trace = []

    def stage(name, status, detail, began):
        trace.append({
            "stage": name,
            "status": status,
            "result": detail,
            "duration_ms": round(
                (perf_counter() - began) * 1000,
                3,
            ),
        })

    stage(
        "schema_validation",
        "passed",
        {"credit_id": credit_id},
        started,
    )

    began = perf_counter()

    result = inspect_carbon_credit(credit_id)

    stage(
        "ledger_inspection",
        "passed",
        {
            "peer_consistency": result["peer_consistency"],
            "lifecycle_integrity": result["lifecycle_integrity"],
            "origin_integrity": result["origin_integrity"],
        },
        began,
    )

    credit = result["credit"]

    began = perf_counter()

    if credit.get("verificationPolicyId"):
        inventory = read_consistent(
            "/v1/credits",
            list,
        )

        verification = read_consistent(
            "/v1/verifications/"
            + credit["originRegistry"]
            + "/"
            + credit["evidenceHash"],
            dict,
        )

        policy = read_consistent(
            "/v1/policy",
            dict,
        )

        allocation = inspect_allocation(
            credit,
            verification,
            inventory,
            policy,
        )

        latest = read_consistent(
            "/v1/credits",
            list,
        )

        require(
            sorted(map(canonical, inventory))
            == sorted(map(canonical, latest)),
            "Ledger inventory changed during inspection",
        )

        result["allocation"] = allocation
        result["verification_status"] = "allocation_reconciled"

        stage(
            "allocation_reconciliation",
            "passed",
            allocation,
            began,
        )

    else:
        result["allocation"] = None

        stage(
            "allocation_reconciliation",
            "pending",
            {"reason": "legacy_policy_missing"},
            began,
        )

    began = perf_counter()

    stage(
        "external_assurance",
        "pending",
        {
            "external_double_counting": "not_determined",
            "independent_assurance": "not_granted",
            "externally_certified": False,
        },
        began,
    )


    began = perf_counter()

    root = (
        Path(__file__).resolve().parents[1]
        / "blockchain" / "registry_data"
    )

    reconciliation = reconcile({
        "TEST-REGISTRY-A": json.loads(
            (root / "registry_a.json").read_text()
        ),
        "TEST-REGISTRY-B": json.loads(
            (root / "registry_b.json").read_text()
        ),
    })

    result["test_registry_reconciliation"] = reconciliation

    stage(
        "test_registry_reconciliation",
        "flagged" if reconciliation["conflict_count"] else "passed",
        reconciliation,
        began,
    )

    result.update({
        "request_sha256": hashlib.sha256(raw).hexdigest(),
        "execution_trace": trace,
        "duration_ms": round(
            (perf_counter() - started) * 1000,
            3,
        ),
    })

    return result


def summarize_ledger(result: dict) -> str:
    credit = result["credit"]

    summary = (
        f"Carbon credit {result['credit_id']} inspected. "
        f"Quantity: {credit['quantityKgCO2e']} kg CO2e. "
        f"Status: {credit['status']}. "
        f"Current owner: {credit['ownerMSP']}. "
        "Both Fabric organizations returned matching records. "
        "Lifecycle and origin integrity checks passed. "
    )

    allocation = result.get("allocation")

    if allocation is not None:
        summary += (
            f"Approved allocation: "
            f"{allocation['approved_quantity_kg']} kg. "
            f"Issued allocation: "
            f"{allocation['issued_quantity_kg']} kg. "
            f"Remaining allocation: "
            f"{allocation['remaining_quantity_kg']} kg. "
        )
    else:
        summary += (
            "Legacy credit: verification policy unavailable. "
        )

    return summary + (
        "These are simulated carbon credits. "
        "External certification and external double counting "
        "have not been independently verified. "
        "No ledger transaction was submitted."
    )
