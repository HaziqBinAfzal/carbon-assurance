from typing import Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)

from app.core.authorization import require_roles
from app.api.auth import check_origin

from app.services.blockchain.transactions import (
    submit_transaction,
)

from app.services.blockchain.transaction_audit import (
    reserve,
    complete,
    get_request,
    recent_requests,
)


router = APIRouter(
    prefix="/api/blockchain/transactions",
    tags=["Blockchain transactions"],
)

ID_PATTERN = r"^[A-Z0-9][A-Z0-9_-]{2,79}$"
HASH_PATTERN = r"^[a-f0-9]{64}$"

POLICY = {
    "sustainability": {
        "registry": "org1",
        "operations": {
            "issue",
            "transfer",
            "retire",
        },
    },
    "verifier": {
        "registry": "org2",
        "operations": {"approve"},
    },
}


class TransactionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID

    operation: Literal[
        "approve",
        "issue",
        "transfer",
        "retire",
    ]

    creditId: str | None = Field(
        default=None,
        pattern=ID_PATTERN,
    )

    projectId: str | None = Field(
        default=None,
        pattern=ID_PATTERN,
    )

    issuerMSP: Literal["Org1MSP", "Org2MSP"] | None = None

    destinationMSP: Literal[
        "Org1MSP",
        "Org2MSP",
    ] | None = None

    quantityKg: int | None = Field(
        default=None,
        gt=0,
        le=1000000000,
        strict=True,
    )

    vintage: int | None = Field(
        default=None,
        ge=2000,
        le=2100,
        strict=True,
    )

    evidenceHash: str | None = Field(
        default=None,
        pattern=HASH_PATTERN,
    )

    reason: str | None = Field(
        default=None,
        min_length=5,
        max_length=500,
    )


def authorized_payload(body, user):
    policy = POLICY.get(user["role"])

    if (
        not policy
        or body.operation not in policy["operations"]
    ):
        raise HTTPException(
            status_code=403,
            detail="Operation not permitted for this role",
        )

    payload = body.model_dump(
        exclude={"request_id"},
        exclude_none=True,
    )

    requirements = {
        "approve": {
            "issuerMSP",
            "projectId",
            "quantityKg",
            "vintage",
            "evidenceHash",
        },
        "issue": {
            "creditId",
            "projectId",
            "quantityKg",
            "vintage",
            "evidenceHash",
        },
        "transfer": {
            "creditId",
            "destinationMSP",
        },
        "retire": {
            "creditId",
            "reason",
        },
    }

    supplied = set(payload) - {"operation"}

    if supplied != requirements[body.operation]:
        raise HTTPException(
            status_code=422,
            detail="Invalid operation-specific fields",
        )

    if body.operation == "approve":
        if body.issuerMSP != "Org1MSP":
            raise HTTPException(
                status_code=422,
                detail="Independent verification required",
            )

    if body.operation == "transfer":
        if body.destinationMSP != "Org2MSP":
            raise HTTPException(
                status_code=422,
                detail="Invalid destination registry",
            )

    if body.operation == "retire":
        reason = body.reason.strip()

        if len(reason) < 5:
            raise HTTPException(
                status_code=422,
                detail="Retirement reason required",
            )

        payload["reason"] = reason

    payload["registry"] = policy["registry"]

    return payload


def receipt_response(record, replayed=False):
    statuses = {
        "PENDING": 202,
        "COMMITTED": 200,
        "NOT_SUBMITTED": 422,
        "INVALID": 409,
        "UNKNOWN": 503,
    }

    return JSONResponse(
        status_code=statuses[record["status"]],
        content=jsonable_encoder({
            "receipt": record,
            "replayed": replayed,
        }),
    )


@router.get("")
def list_transactions(
    user=Depends(
        require_roles("sustainability", "verifier")
    ),
):
    return recent_requests(user["id"])


@router.get("/{request_id}")
def transaction_details(
    request_id: UUID,
    user=Depends(
        require_roles("sustainability", "verifier")
    ),
):
    record = get_request(
        request_id,
        user["id"],
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Transaction receipt not found",
        )

    return record


@router.post("")
def execute_transaction(
    body: TransactionRequest,
    request: Request,
    user=Depends(
        require_roles("sustainability", "verifier")
    ),
):
    check_origin(request)

    payload = authorized_payload(body, user)

    created, record = reserve(
        body.request_id,
        user,
        payload,
    )

    if record is None:
        raise HTTPException(
            status_code=409,
            detail="Request identifier conflict",
        )

    if not created:
        return receipt_response(
            record,
            replayed=True,
        )

    result = submit_transaction(payload)

    record = complete(
        body.request_id,
        user,
        result,
    )

    return receipt_response(record)
