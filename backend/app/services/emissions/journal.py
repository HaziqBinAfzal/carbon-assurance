"""Persistent telemetry replay protection."""

import hashlib
import json
import os

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def payload_digest(record):
    canonical = json.dumps(
        record,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()

    return hashlib.sha256(canonical).hexdigest()


def reserve_measurement(record):
    event_id = record["event_id"]
    digest = payload_digest(record)

    with psycopg.connect(
        os.environ["INGESTION_DATABASE_URL"],
        row_factory=dict_row,
        connect_timeout=5,
    ) as conn:

        conn.execute(
            """
            INSERT INTO assurance.telemetry_ingestion
                (event_id, payload_sha256, measurement)
            VALUES (%s, %s, %s)
            ON CONFLICT (event_id) DO NOTHING
            """,
            (event_id, digest, Jsonb(record)),
        )

        existing = conn.execute(
            """
            SELECT payload_sha256, status, measurement
            FROM assurance.telemetry_ingestion
            WHERE event_id = %s
            FOR UPDATE
            """,
            (event_id,),
        ).fetchone()

        original = existing["payload_sha256"].strip()

        if original != digest:
            conn.execute(
                """
                INSERT INTO assurance.telemetry_conflicts
                    (
                        event_id,
                        original_sha256,
                        conflicting_sha256
                    )
                VALUES (%s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                (event_id, original, digest),
            )

            return "conflict", None

        if existing["status"] == "stored":
            return "duplicate", None

        return "pending", existing["measurement"]


def mark_stored(event_id):
    with psycopg.connect(
        os.environ["INGESTION_DATABASE_URL"],
        connect_timeout=5,
    ) as conn:

        conn.execute(
            """
            UPDATE assurance.telemetry_ingestion
            SET status = 'stored',
                stored_at = now()
            WHERE event_id = %s
            """,
            (event_id,),
        )


def pending_measurements(limit=100):
    with psycopg.connect(
        os.environ["INGESTION_DATABASE_URL"],
        row_factory=dict_row,
        connect_timeout=5,
    ) as conn:
        return conn.execute(
            """
            SELECT event_id, measurement
            FROM assurance.telemetry_ingestion
            WHERE status = 'pending'
            ORDER BY received_at
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
