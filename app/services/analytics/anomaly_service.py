import hashlib

from decimal import Decimal

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect

from app.services.analytics.anomaly_model import (
    MODEL_ID,
    METER_POWER,
    train_detector,
    detect,
)

from app.services.telemetry.validation import METERS


def register_models():

    with connect() as connection:

        for meter_id in METER_POWER:

            _, metrics = train_detector(meter_id)

            registry_id = f"{MODEL_ID}:{meter_id}"

            connection.execute("""
                INSERT INTO ml_models
                    (id, model_type, metrics)
                VALUES (%s, %s, %s)
                ON CONFLICT (id) DO NOTHING
            """, (
                registry_id,
                "industrial_anomaly_detection",
                Jsonb(metrics),
            ))

            stored = connection.execute("""
                SELECT metrics FROM ml_models
                WHERE id = %s
            """, (registry_id,)).fetchone()[0]

            if stored != metrics:
                raise RuntimeError(
                    "Anomaly model version conflict"
                )


def save_alert(connection, record, category, severity, evidence):

    identifier = hashlib.sha256(
        (
            MODEL_ID + ":" +
            record["event_id"] + ":" +
            category
        ).encode()
    ).hexdigest()

    connection.execute("""
        INSERT INTO telemetry_alerts
            (id, period_id, event_id,
             category, severity, evidence)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO NOTHING
    """, (
        identifier,
        record["period_id"],
        record["event_id"],
        category,
        severity,
        Jsonb(evidence),
    ))


def assess_batch(limit=100):

    with connect() as connection:

        with connection.cursor(row_factory=dict_row) as cursor:

            cursor.execute("""
                SELECT
                    t.*,
                    a.id AS accounting_id,
                    a.quantity AS accounting_quantity,
                    a.factor_id AS accounting_factor,
                    a.period_id AS accounting_period,
                    a.meter_id AS accounting_meter,
                    a.source AS accounting_source,
                    a.simulated AS accounting_simulated
                FROM telemetry_events t
                LEFT JOIN activity_records a
                    ON a.id = 'MQTT-' || t.event_id
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM telemetry_assessments x
                    WHERE x.event_id = t.event_id
                    AND x.model_id = %s
                )
                ORDER BY t.received_at
                LIMIT %s
                FOR UPDATE OF t SKIP LOCKED
            """, (MODEL_ID, limit))

            records = cursor.fetchall()

        for record in records:

            data = record["payload"]

            result = detect(
                record["meter_id"],
                data["quantity"],
                data["interval_seconds"],
            )

            evidence = {
                "event_id": record["event_id"],
                "meter_id": record["meter_id"],
                "event_timestamp":
                    record["event_timestamp"].isoformat(),
                "payload_hash": record["payload_hash"],
                "quantity_kwh": data["quantity"],
                "interval_seconds": data["interval_seconds"],
                "influx_synced": record["influx_synced"],
                "detection": result,
            }

            if result["anomalous"]:

                save_alert(
                    connection,
                    record,
                    result["category"],
                    result["severity"],
                    evidence,
                )

            expected_factor = METERS[
                record["topic"]
            ]["factor_id"]

            discrepancies = []

            if record["accounting_id"] is None:

                discrepancies.append(
                    "Accounting record missing"
                )

            else:

                if (
                    record["accounting_quantity"]
                    != Decimal(str(data["quantity"]))
                ):
                    discrepancies.append(
                        "Accounting quantity differs from telemetry"
                    )

                if record["accounting_factor"] != expected_factor:
                    discrepancies.append(
                        "Unexpected emission factor"
                    )

                if record["accounting_period"] != record["period_id"]:
                    discrepancies.append(
                        "Reporting period mismatch"
                    )

                if record["accounting_meter"] != record["meter_id"]:
                    discrepancies.append(
                        "Meter identity mismatch"
                    )

                if record["accounting_source"] != "mqtt_telemetry":
                    discrepancies.append(
                        "Unexpected accounting source"
                    )

                if record["accounting_simulated"] is not True:
                    discrepancies.append(
                        "Simulation provenance mismatch"
                    )

            result["integrity_consistent"] = not discrepancies

            if discrepancies:

                save_alert(
                    connection,
                    record,
                    "accounting_inconsistency",
                    "high",
                    {
                        **evidence,
                        "method": "deterministic_integrity_check",
                        "discrepancies": discrepancies,
                        "human_review_required": True,
                    },
                )

            connection.execute("""
                INSERT INTO telemetry_assessments
                    (event_id, model_id, period_id, result)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """, (
                record["event_id"],
                MODEL_ID,
                record["period_id"],
                Jsonb(result),
            ))

    return len(records)
