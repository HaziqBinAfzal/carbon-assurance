from fastapi import (
    APIRouter, Depends, HTTPException, Request
)

from pydantic import BaseModel, Field

from app.api.auth import check_origin
from app.api.periods import query

from app.core.authorization import (
    require_roles,
    require_period,
)

from app.services.analytics.nlp_service import analyze_report


router = APIRouter(
    prefix="/api",
    tags=["Sustainability NLP"],
)


class ReportInput(BaseModel):

    title: str = Field(min_length=3, max_length=200)

    baseline_period_id: str = Field(
        pattern=r"^\d{4}-\d{2}$"
    )

    text: str = Field(min_length=1, max_length=30000)


@router.post("/periods/{period_id}/nlp-reports")
def submit_report(
    period_id: str,
    payload: ReportInput,
    request: Request,
    user=Depends(require_roles("sustainability")),
):

    check_origin(request)

    require_period(period_id, user)
    require_period(payload.baseline_period_id, user)

    try:

        return analyze_report(
            period_id,
            payload.baseline_period_id,
            payload.title,
            payload.text,
            user["id"],
        )

    except LookupError as error:

        raise HTTPException(404, str(error))

    except ValueError as error:

        raise HTTPException(422, str(error))


@router.get("/periods/{period_id}/nlp-reports")
def reports(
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
        raise HTTPException(404, "Reporting period not found")

    records = query("""
        SELECT DISTINCT ON (r.id)
            r.id, r.title, r.report_text,
            r.baseline_period_id,
            a.result, a.created_at
        FROM sustainability_reports r
        JOIN nlp_assessments a
            ON a.report_id = r.id
        WHERE r.period_id = %s
        ORDER BY r.id, a.created_at DESC, a.id DESC
    """, (period_id,))

    return {
        "period_id": period_id,
        "reports": records,
    }
