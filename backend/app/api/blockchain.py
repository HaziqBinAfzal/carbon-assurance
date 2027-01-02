"""Administrator-scoped blockchain queries."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field

from app.core.authorization import require_roles
from app.services.blockchain import (
    BlockchainUnavailable,
    BlockchainQueryFailed,
    query_blockchain,
)


router = APIRouter(
    prefix="/api/blockchain",
    tags=["Blockchain"],
    dependencies=[Depends(require_roles("administrator"))],
)

Identifier = Annotated[
    str,
    Path(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    ),
]


class DuplicateRequest(BaseModel):
    project_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    )
    vintage: int = Field(ge=1900, le=9999)
    unit_serial: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    )


def execute(operation: str, *arguments: str):
    try:
        return query_blockchain(operation, *arguments)
    except BlockchainUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail="Blockchain service unavailable",
        ) from exc
    except BlockchainQueryFailed as exc:
        raise HTTPException(
            status_code=502,
            detail="Blockchain query unsuccessful",
        ) from exc


@router.get("/credits/{credit_id}")
def read_credit(credit_id: Identifier):
    return execute("read", credit_id)


@router.get("/credits/{credit_id}/history")
def credit_history(credit_id: Identifier):
    return {
        "credit_id": credit_id,
        "order": "newest_first",
        "transactions": execute("history", credit_id),
    }


@router.post("/duplicates/check")
def check_duplicate(request: DuplicateRequest):
    reserved = execute(
        "duplicate",
        request.project_id,
        str(request.vintage),
        request.unit_serial,
    )

    return {
        "project_id": request.project_id,
        "vintage": request.vintage,
        "unit_serial": request.unit_serial,
        "reserved": reserved,
    }


@router.post("/registry/conflicts")
def registry_conflicts(request: DuplicateRequest):
    conflicts = execute(
        "registry-conflicts",
        request.project_id,
        str(request.vintage),
        request.unit_serial,
    )

    return {
        "project_id": request.project_id,
        "vintage": request.vintage,
        "unit_serial": request.unit_serial,
        "conflict_count": len(conflicts),
        "conflicts": conflicts,
        "external_registry_coverage_verified": False,
    }


@router.get("/evidence/{evidence_id}/anchor")
def evidence_anchor(evidence_id: Identifier):
    return execute("read-anchor", evidence_id)
