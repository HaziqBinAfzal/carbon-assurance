from fastapi import APIRouter, Depends, HTTPException

from psycopg.rows import dict_row

from app.core.database import connect
from app.core.security import current_user
from app.core.authorization import require_period


router = APIRouter(
    prefix="/api",
    tags=["Industrial telemetry"],
)


@router.get("/periods/{period_id}/telemetry")
def telemetry(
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
                SELECT id, status
                FROM reporting_periods
                WHERE id = %s
            """, (period_id,))

            period = cursor.fetchone()

            if period is None:
                raise HTTPException(
                    404, "Reporting period not found"
                )

            cursor.execute("""
                SELECT
                    meter_id,
                    COUNT(*) AS readings,
                    COUNT(*) FILTER (
                        WHERE influx_synced
                    ) AS synchronized,
                    MAX(event_timestamp) AS last_reading,
                    SUM(
                        (payload->>'quantity')::numeric
                    ) AS consumption_kwh
                FROM telemetry_events
                WHERE period_id = %s
                GROUP BY meter_id
                ORDER BY meter_id
            """, (period_id,))

            meters = cursor.fetchall()

            cursor.execute("""
                SELECT DISTINCT ON (meter_id)
                    meter_id,
                    event_timestamp,
                    payload->>'quantity' AS quantity_kwh,
                    payload->>'interval_seconds'
                        AS interval_seconds,
                    EXTRACT(EPOCH FROM (
                        NOW() - event_timestamp
                    )) AS age_seconds
                FROM telemetry_events
                WHERE period_id = %s
                ORDER BY meter_id, event_timestamp DESC
            """, (period_id,))

            latest = {
                row["meter_id"]: row
                for row in cursor.fetchall()
            }

            cursor.execute("""
                SELECT *
                FROM (
                    SELECT
                        meter_id,
                        event_timestamp,
                        (payload->>'quantity')::numeric
                            AS quantity_kwh,
                        ROW_NUMBER() OVER (
                            PARTITION BY meter_id
                            ORDER BY event_timestamp DESC
                        ) AS position
                    FROM telemetry_events
                    WHERE period_id = %s
                ) readings
                WHERE position <= 30
                ORDER BY event_timestamp
            """, (period_id,))

            series = cursor.fetchall()

            cursor.execute("""
                SELECT
                    COUNT(*) AS events,
                    COUNT(*) FILTER (
                        WHERE influx_synced
                    ) AS synchronized,
                    COUNT(*) FILTER (
                        WHERE NOT influx_synced
                    ) AS pending
                FROM telemetry_events
                WHERE period_id = %s
            """, (period_id,))

            statistics = cursor.fetchone()

            rejection_count = None

            if user["role"] == "sustainability":

                cursor.execute("""
                    SELECT COUNT(*) AS count
                    FROM telemetry_rejections
                    WHERE received_at >
                        NOW() - INTERVAL '24 hours'
                """)

                rejection_count = cursor.fetchone()["count"]

            for meter in meters:

                reading = latest[meter["meter_id"]]

                meter["latest"] = reading

                threshold = max(
                    35,
                    int(reading["interval_seconds"]) * 3,
                )

                meter["activity_status"] = (
                    "recent"
                    if float(reading["age_seconds"]) <= threshold
                    else "stale"
                )

            return {
                "period_id": period_id,
                "meters": meters,
                "statistics": statistics,
                "series": series,
                "rejections_last_24h": rejection_count,
                "simulated": True,
                "status_definition":
                    "Recent telemetry indicates recent data receipt, "
                    "not independently verified device connectivity.",
            }
