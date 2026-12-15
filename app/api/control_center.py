from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from fastapi import APIRouter, Depends, HTTPException

from app.core.authorization import require_roles

router = APIRouter(
    prefix="/api/control-center",
    tags=["ESG Control Center"],
)


def collection_connection():
    path = Path("/run/veridian-collection/reader.env")

    try:
        config = dict(
            line.split("=", 1)
            for line in path.read_text().splitlines()
            if line.strip() and "=" in line
        )

        return psycopg.connect(
            host="carbon-assurance-postgres-1",
            port=5432,
            dbname=config["COLLECTION_DB_NAME"],
            user=config["COLLECTION_DB_USER"],
            password=config["COLLECTION_DB_PASSWORD"],
            connect_timeout=5,
            options="-c default_transaction_read_only=on "
                    "-c statement_timeout=5000",
            row_factory=dict_row,
        )

    except (OSError, KeyError, psycopg.Error):
        raise HTTPException(
            503, "Collection data unavailable"
        ) from None


@router.get("/overview")
def overview(
    user=Depends(require_roles(
        "sustainability", "verifier"
    )),
):
    try:
        with collection_connection() as conn:
            conn.execute(
                "SET TRANSACTION ISOLATION LEVEL "
                "REPEATABLE READ READ ONLY"
            )

            period = conn.execute("""
                SELECT p.id, p.status
                FROM reporting_periods p
                WHERE p.company_id = 'APEX'
                  AND EXISTS (
                    SELECT 1 FROM telemetry_events t
                    WHERE t.period_id = p.id
                  )
                ORDER BY p.start_date DESC
                LIMIT 1
            """).fetchone()

            if period is None:
                return {
                    "status": "no_data",
                    "simulated": True,
                }

            pid = period["id"]

            statistics = conn.execute("""
                SELECT COUNT(*) AS events,
                       COUNT(*) FILTER (
                           WHERE influx_synced
                       ) AS synchronized,
                       COUNT(*) FILTER (
                           WHERE NOT influx_synced
                       ) AS pending,
                       MAX(event_timestamp) AS latest_reading
                FROM telemetry_events
                WHERE period_id = %s
            """, (pid,)).fetchone()

            meters = conn.execute("""
                SELECT meter_id,
                       COUNT(*) AS readings,
                       SUM(
                           (payload->>'quantity')::numeric
                       ) AS consumption_kwh,
                       MAX(event_timestamp) AS last_reading
                FROM telemetry_events
                WHERE period_id = %s
                GROUP BY meter_id
                ORDER BY meter_id
            """, (pid,)).fetchall()

            series = conn.execute("""
                SELECT meter_id,
                       event_timestamp,
                       quantity_kwh
                FROM (
                    SELECT meter_id,
                           event_timestamp,
                           (payload->>'quantity')::numeric
                               AS quantity_kwh,
                           ROW_NUMBER() OVER (
                               PARTITION BY meter_id
                               ORDER BY event_timestamp DESC,
                                        event_id DESC
                           ) AS position
                    FROM telemetry_events
                    WHERE period_id = %s
                ) ranked
                WHERE position <= 60
                ORDER BY event_timestamp
            """, (pid,)).fetchall()

            emissions = conn.execute("""
                SELECT f.scope,
                       SUM(
                           a.quantity * f.kg_co2e_per_unit
                       ) / 1000 AS tco2e,
                       COUNT(*) AS activity_records
                FROM activity_records a
                JOIN emission_factors f
                    ON f.id = a.factor_id
                WHERE a.period_id = %s
                GROUP BY f.scope
                ORDER BY f.scope
            """, (pid,)).fetchall()

            alerts = conn.execute("""
                SELECT COUNT(*) AS total,
                       COUNT(*) FILTER (
                           WHERE status = 'open'
                       ) AS open
                FROM telemetry_alerts
                WHERE period_id = %s
            """, (pid,)).fetchone()

            assessed = conn.execute("""
                SELECT COUNT(*) AS assessed
                FROM telemetry_assessments
                WHERE period_id = %s
            """, (pid,)).fetchone()

            return {
                "status": "available",
                "company_id": "APEX",
                "period": period,
                "statistics": statistics,
                "meters": meters,
                "series": series,
                "emissions": emissions,
                "alerts": alerts,
                "assessments": assessed,
                "retrieved_at": datetime.now(timezone.utc),
                "simulated": True,
                "independent_assurance": "not_granted",
                "legal_compliance": "not_determined",
                "source": "collection_postgresql",
            }

    except psycopg.Error:
        raise HTTPException(
            503, "Collection query unavailable"
        ) from None
