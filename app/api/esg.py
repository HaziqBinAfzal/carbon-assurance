from fastapi import APIRouter, Depends, HTTPException

from app.api.periods import query

from app.core.authorization import (
    require_roles,
    require_period,
)

router = APIRouter(prefix="/api", tags=["ESG intelligence"])


@router.get("/periods/{period_id}/esg-assessments")
def esg_assessments(
    period_id: str,
    user=Depends(
        require_roles("sustainability", "verifier")
    ),
):

    require_period(period_id, user)

    if not query(
        "SELECT id FROM reporting_periods WHERE id = %s",
        (period_id,),
    ):
        raise HTTPException(
            404, "Reporting period not found"
        )

    assessments = query("""
        SELECT DISTINCT ON (claim_id, model_id) *
        FROM esg_ml_assessments
        WHERE period_id = %s
        ORDER BY claim_id, model_id, created_at DESC, id DESC
    """, (period_id,))

    models = query("""
        SELECT id, model_type, metrics
        FROM ml_models
        WHERE id = 'esg-inconsistency-rf-v1'
    """)

    return {
        "period_id": period_id,
        "assessments": assessments,
        "models": models,
        "simulated": True,
        "independently_verified": False,
    }
