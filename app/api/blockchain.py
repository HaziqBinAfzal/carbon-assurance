from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
)

from app.core.authorization import require_roles
from app.services.blockchain.gateway import (
    gateway_get,
    GatewayUnavailable,
    GatewayQueryFailed,
)


router = APIRouter(
    prefix="/api/blockchain",
    tags=["Blockchain"],
    dependencies=[
        Depends(
            require_roles(
                "sustainability",
                "verifier",
            )
        )
    ],
)

Registry = Literal["org1", "org2"]

ID_PATTERN = r"^[A-Z0-9][A-Z0-9_-]{2,79}$"
HASH_PATTERN = r"^[a-f0-9]{64}$"


def fetch(path, registry="org1"):

    try:
        return gateway_get(path, registry)

    except GatewayUnavailable as exc:

        raise HTTPException(
            status_code=503,
            detail="Blockchain temporarily unavailable",
        ) from exc

    except GatewayQueryFailed as exc:

        raise HTTPException(
            status_code=502,
            detail="Blockchain query unsuccessful",
        ) from exc


@router.get("/status")
def blockchain_status():

    result = fetch("/ready")

    return {
        "status": result["status"],
        "registries": result["registries"],
        "channel": result["channel"],
        "chaincode": result["chaincode"],
        "mode": "read-only",
        "simulated_credits": True,
    }


@router.get("/credits")
def credits(registry: Registry = "org1"):

    return fetch("/v1/credits", registry)


@router.get("/credits/{credit_id}")
def credit_details(
    credit_id: str = Path(pattern=ID_PATTERN),
    registry: Registry = "org1",
):

    return fetch(
        f"/v1/credits/{credit_id}",
        registry,
    )


@router.get("/credits/{credit_id}/history")
def credit_history(
    credit_id: str = Path(pattern=ID_PATTERN),
    registry: Registry = "org1",
):

    return fetch(
        f"/v1/credits/{credit_id}/history",
        registry,
    )


@router.get("/policy")
def verification_policy(
    registry: Registry = "org1",
):

    return fetch("/v1/policy", registry)


@router.get("/origins/{project_id}/{vintage}")
def carbon_origin(
    project_id: str = Path(pattern=ID_PATTERN),
    vintage: int = Path(ge=2000, le=2100),
    registry: Registry = "org1",
):

    return fetch(
        f"/v1/origins/{project_id}/{vintage}",
        registry,
    )


@router.get("/verifications/{issuer}/{evidence_hash}")
def verification_record(
    issuer: Literal["Org1MSP", "Org2MSP"],
    evidence_hash: str = Path(pattern=HASH_PATTERN),
    registry: Registry = "org1",
):

    return fetch(
        f"/v1/verifications/{issuer}/{evidence_hash}",
        registry,
    )


@router.get("/summary")
def blockchain_summary(
    registry: Registry = "org1",
):

    records = fetch("/v1/credits", registry)

    active = [
        credit for credit in records
        if credit["status"] == "ACTIVE"
    ]

    retired = [
        credit for credit in records
        if credit["status"] == "RETIRED"
    ]

    verified = [
        credit for credit in records
        if credit.get("verificationPolicyId")
    ]

    return {
        "total_credits": len(records),
        "active_credits": len(active),
        "retired_credits": len(retired),
        "verified_credits": len(verified),
        "active_quantity_kg": sum(
            credit["quantityKgCO2e"]
            for credit in active
        ),
        "retired_quantity_kg": sum(
            credit["quantityKgCO2e"]
            for credit in retired
        ),
        "total_quantity_kg": sum(
            credit["quantityKgCO2e"]
            for credit in records
        ),
        "simulated": True,
        "externally_certified": False,
        "gross_emissions_adjustment": False,
    }
