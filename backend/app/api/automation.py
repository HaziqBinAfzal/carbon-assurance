"""Authenticated access to actual automation execution history."""

from fastapi import APIRouter, Depends

from app.core.authorization import require_roles
from app.api.audit import connection

router = APIRouter(
    prefix="/api/automation",
    tags=["Automation"],
    dependencies=[
        Depends(require_roles("administrator"))
    ],
)


@router.get("/jobs")
def jobs():
    with connection() as conn:
        return conn.execute(
            """
            SELECT *
            FROM assurance.automation_jobs
            ORDER BY id
            """
        ).fetchall()


@router.get("/runs")
def runs():
    with connection() as conn:
        return conn.execute(
            """
            SELECT *
            FROM assurance.automation_runs
            ORDER BY started_at DESC
            LIMIT 100
            """
        ).fetchall()
