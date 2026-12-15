from fastapi import APIRouter, Depends, HTTPException, Request
from app.api.auth import check_origin
from app.services.compliance.profiles import (
    RegulatoryProfile, get_profile, save_profile,
)

from app.core.authorization import (
    require_roles,
    require_period,
)

from app.services.compliance.register import REGISTER_VERSION

from app.services.compliance.monitor import source_status

from app.services.compliance.assessment import assess_period


router = APIRouter(tags=["Regulatory compliance"])


@router.get("/api/compliance/sources")
def sources(
    user=Depends(require_roles(
        "sustainability", "verifier", "auditor"
    )),
):

    return {
        "register_version": REGISTER_VERSION,
        "sources": source_status(),
        "legal_review_required": True,
    }


@router.get("/api/periods/{period_id}/compliance")
def compliance(
    period_id: str,
    user=Depends(require_roles(
        "sustainability", "verifier", "auditor"
    )),
):

    require_period(period_id, user)

    return assess_period(period_id)


@router.get("/api/periods/{period_id}/regulatory-profile")
def regulatory_profile(
    period_id: str,
    user=Depends(require_roles(
        "sustainability", "verifier", "auditor"
    )),
):
    require_period(period_id, user)
    return {
        "profile": get_profile(period_id),
        "independently_verified": False,
    }


@router.put("/api/periods/{period_id}/regulatory-profile")
def update_regulatory_profile(
    period_id: str,
    body: RegulatoryProfile,
    request: Request,
    user=Depends(require_roles("sustainability")),
):
    check_origin(request)
    require_period(period_id, user)

    try:
        return {
            "profile": save_profile(period_id, body, user["id"]),
            "independently_verified": False,
            "fresh_snapshot_required": True,
        }
    except LookupError as error:
        raise HTTPException(404, str(error))
    except ValueError as error:
        raise HTTPException(409, str(error))
