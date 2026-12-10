from fastapi import APIRouter, Depends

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
