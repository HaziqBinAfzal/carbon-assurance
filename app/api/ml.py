from fastapi import APIRouter, Depends, HTTPException

from app.api.periods import query
from app.core.security import current_user
from app.core.authorization import require_period


router = APIRouter(prefix="/api", tags=["Machine learning"])


@router.get("/periods/{period_id}/freight-estimates")
def freight_estimates(
    period_id: str,
    user=Depends(current_user),
):

    require_period(period_id, user)

    if not query(
        "SELECT id FROM reporting_periods WHERE id = %s",
        (period_id,)
    ):
        raise HTTPException(404, "Reporting period not found")

    records = query("""
        SELECT *
        FROM freight_estimates
        WHERE period_id = %s
        ORDER BY shipment_id
    """, (period_id,))

    models = query("""
        SELECT DISTINCT m.*
        FROM ml_models m
        JOIN freight_estimates f
            ON f.model_id = m.id
        WHERE f.period_id = %s
    """, (period_id,))

    return {
        "period_id": period_id,
        "estimates": records,
        "models": models,
        "scope": 3,
        "simulated": True,
        "assurance_status": "not_independently_verified",
    }
