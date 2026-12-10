from fastapi import APIRouter, Depends, HTTPException

from app.api.periods import query
from app.core.database import connect
from app.core.security import current_user
from app.core.authorization import require_period

from psycopg.rows import dict_row


router = APIRouter(
    prefix="/api",
    tags=["Emissions anomalies"],
)


@router.get("/periods/{period_id}/anomalies")
def anomalies(
    period_id: str,
    user=Depends(current_user),
):

    require_period(period_id, user)

    with connect() as connection:

        connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
        )

        with connection.cursor(row_factory=dict_row) as cursor:

            cursor.execute("""
                SELECT id FROM reporting_periods
                WHERE id = %s
            """, (period_id,))

            if not cursor.fetchone():
                raise HTTPException(
                    404, "Reporting period not found"
                )

            cursor.execute("""
                SELECT COUNT(*) AS assessed
                FROM telemetry_assessments
                WHERE period_id = %s
            """, (period_id,))

            assessed = cursor.fetchone()["assessed"]

            cursor.execute("""
                SELECT COUNT(*) AS events
                FROM telemetry_events
                WHERE period_id = %s
            """, (period_id,))

            events = cursor.fetchone()["events"]

            cursor.execute("""
                SELECT COUNT(*) AS count
                FROM telemetry_alerts
                WHERE period_id = %s
                AND status = 'open'
            """, (period_id,))

            count = cursor.fetchone()["count"]

            cursor.execute("""
                SELECT *
                FROM telemetry_alerts
                WHERE period_id = %s
                ORDER BY created_at DESC
                LIMIT 100
            """, (period_id,))

            alerts = cursor.fetchall()

            cursor.execute("""
                SELECT DISTINCT m.*
                FROM ml_models m
                JOIN telemetry_events t
                    ON m.id =
                        'industrial-isolation-forest-v1:'
                        || t.meter_id
                WHERE t.period_id = %s
            """, (period_id,))

            models = cursor.fetchall()

            return {
                "period_id": period_id,
                "assessed_events": assessed,
                "pending_assessment": max(
                    events - assessed, 0
                ),
                "open_alerts": count,
                "alerts": alerts,
                "models": models,
                "simulated": True,
            }
