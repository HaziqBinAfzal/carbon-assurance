from copy import deepcopy

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)

from app.api.periods import query
from app.api.auth import check_origin
from app.core.database import connect
from app.core.security import current_user, audit
from app.core.authorization import (
    require_roles,
    require_period,
    allowed_periods,
)
from app.services.emissions.calculator import get_inventory
from app.services.analytics.claim_analysis import analyze_period

router = APIRouter(
    prefix="/api",
    tags=["Carbon analysis"],
)


@router.get("/periods/{period_id}/inventory")
def emissions_inventory(
    period_id: str,
    user=Depends(current_user),
):
    require_period(period_id, user)

    try:
        return get_inventory(period_id)
    except LookupError:
        raise HTTPException(404, "Reporting period not found")


@router.post("/periods/{period_id}/analyze")
def run_analysis(
    period_id: str,
    request: Request,
    user=Depends(require_roles("sustainability")),
):
    check_origin(request)
    require_period(period_id, user)

    try:
        results = analyze_period(period_id)

        with connect() as connection:
            with connection.cursor() as cursor:
                audit(
                    cursor,
                    user["id"],
                    "claim_analysis",
                    period_id,
                    "success",
                )

        return {
            "period_id": period_id,
            "results": results,
        }

    except LookupError:
        raise HTTPException(404, "Reporting period not found")


@router.get("/periods/{period_id}/findings")
def findings(
    period_id: str,
    user=Depends(current_user),
):
    require_period(period_id, user)

    exists = query(
        "SELECT id FROM reporting_periods WHERE id = %s",
        (period_id,)
    )

    if not exists:
        raise HTTPException(404, "Reporting period not found")

    records = query("""
        SELECT * FROM findings
        WHERE period_id = %s
        ORDER BY created_at, id
    """, (period_id,))

    allowed = allowed_periods(user)

    if allowed is not None:
        records = deepcopy(records)

        for record in records:
            details = record["details"]

            baseline_id = details.get("baseline_period_id")

            if baseline_id not in allowed:
                details["baseline_evidence"] = []
                details["baseline_tco2e"] = None
                details["actual_change_pct"] = None
                details["discrepancy_pp"] = None
                details["baseline_restricted"] = True

    return records
