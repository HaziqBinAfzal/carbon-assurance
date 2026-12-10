from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.auth import check_origin
from app.core.authorization import require_roles, require_period
from app.services.audit.evidence import (
    collect_evidence,
    list_evidence,
    get_evidence,
    evidence_digest,
)


router = APIRouter(
    prefix="/api/periods",
    tags=["Audit evidence"],
)


@router.post("/{period_id}/evidence")
def capture(
    period_id: str,
    request: Request,
    user=Depends(require_roles("sustainability", "verifier")),
):
    check_origin(request)

    require_period(period_id, user)

    try:
        return collect_evidence(period_id, user["id"])

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )


@router.get("/{period_id}/evidence")
def snapshots(
    period_id: str,
    user=Depends(require_roles(
        "sustainability", "verifier", "auditor"
    )),
):
    require_period(period_id, user)

    return list_evidence(period_id)


@router.get("/{period_id}/evidence/{snapshot_id}")
def snapshot(
    period_id: str,
    snapshot_id: str,
    user=Depends(require_roles(
        "sustainability", "verifier", "auditor"
    )),
):
    require_period(period_id, user)

    result = get_evidence(period_id, snapshot_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Evidence snapshot not found",
        )

    result["hash_matches"] = (
        evidence_digest(result["evidence"])
        == result["content_sha256"]
    )

    return result
