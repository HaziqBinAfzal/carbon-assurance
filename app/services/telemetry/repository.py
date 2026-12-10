import calendar
import hashlib
import json

from datetime import date

from psycopg.types.json import Jsonb

from app.core.database import connect
from app.services.telemetry.validation import validate


def reject(topic, payload, reason):
    fingerprint = hashlib.sha256(payload).hexdigest()

    with connect() as connection:
        connection.execute("""
            INSERT INTO telemetry_rejections
                (topic, reason, payload_hash)
            VALUES (%s, %s, %s)
        """, (
            topic,
            str(reason)[:500],
            fingerprint,
        ))


def ingest(topic, payload):

    try:
        event = validate(topic, payload)

    except ValueError as error:
        reject(topic, payload, error)
        return "rejected"

    timestamp = event["timestamp"]
    data = event["data"]

    year = timestamp.year
    month = timestamp.month

    period_id = f"{year:04d}-{month:02d}"

    start = date(year, month, 1)

    end = date(
        year,
        month,
        calendar.monthrange(year, month)[1],
    )

    canonical = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()

    fingerprint = hashlib.sha256(canonical).hexdigest()

    with connect() as connection:

        existing = connection.execute("""
            SELECT payload_hash
            FROM telemetry_events
            WHERE event_id = %s
        """, (event["event_id"],)).fetchone()

        if existing:

            if existing[0] != fingerprint:
                connection.execute("""
                    INSERT INTO telemetry_rejections
                        (topic, reason, payload_hash)
                    VALUES (%s, %s, %s)
                """, (
                    topic,
                    "Conflicting duplicate event identifier",
                    fingerprint,
                ))

                return "conflict"

            return "duplicate"

        connection.execute("""
            INSERT INTO reporting_periods
                (id, company_id, start_date, end_date)
            VALUES (%s, 'APEX', %s, %s)
            ON CONFLICT (id) DO NOTHING
        """, (period_id, start, end))

        period = connection.execute("""
            SELECT status, company_id
            FROM reporting_periods
            WHERE id = %s
            FOR UPDATE
        """, (period_id,)).fetchone()

        if period != ("collecting", "APEX"):
            connection.execute("""
                INSERT INTO telemetry_rejections
                    (topic, reason, payload_hash)
                VALUES (%s, %s, %s)
            """, (
                topic,
                "Reporting period is not accepting records",
                fingerprint,
            ))

            return "rejected"

        inserted = connection.execute("""
            INSERT INTO telemetry_events
                (event_id, meter_id, period_id,
                 event_timestamp, topic,
                 payload, payload_hash)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (event_id) DO NOTHING
            RETURNING event_id
        """, (
            event["event_id"],
            data["meter_id"],
            period_id,
            timestamp,
            topic,
            Jsonb(data),
            fingerprint,
        )).fetchone()

        if inserted is None:
            existing = connection.execute("""
                SELECT payload_hash
                FROM telemetry_events
                WHERE event_id = %s
            """, (event["event_id"],)).fetchone()

            if existing[0] != fingerprint:
                connection.execute("""
                    INSERT INTO telemetry_rejections
                        (topic, reason, payload_hash)
                    VALUES (%s, %s, %s)
                """, (
                    topic,
                    "Conflicting duplicate event identifier",
                    fingerprint,
                ))
                return "conflict"

            return "duplicate"

        connection.execute("""
            INSERT INTO activity_records
                (id, period_id, factor_id,
                 meter_id, quantity, source, simulated)
            VALUES (%s, %s, %s, %s, %s, %s, TRUE)
        """, (
            "MQTT-" + event["event_id"],
            period_id,
            event["factor_id"],
            data["meter_id"],
            event["quantity"],
            "mqtt_telemetry",
        ))

    return "accepted"
