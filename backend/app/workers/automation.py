from datetime import timedelta
"""Persistent regulatory and emissions automation."""

import hashlib
import json
import logging
import os
import time

from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.services.regulatory.monitoring import check_source
from app.services.emissions.storage import query_measurements


logging.basicConfig(level=logging.INFO)
log = logging.getLogger("automation")


def connection():
    return psycopg.connect(
        os.environ["DATABASE_URL"],
        row_factory=dict_row,
        connect_timeout=5,
    )


def monitor_regulations():
    with connection() as conn:
        sources = conn.execute(
            """
            SELECT id
            FROM assurance.regulatory_sources
            ORDER BY id
            """
        ).fetchall()

    results = []

    for item in sources:
        with connection() as conn:
            source = conn.execute(
                """
                SELECT *
                FROM assurance.regulatory_sources
                WHERE id = %s
                FOR UPDATE
                """,
                (item["id"],),
            ).fetchone()

            result = check_source(
                source["source_url"],
                source["content_sha256"],
            )

            conn.execute(
                """
                UPDATE assurance.regulatory_sources
                SET last_checked_at = %s,
                    last_http_status = %s,
                    content_sha256 = %s,
                    monitoring_status = %s
                WHERE id = %s
                """,
                (
                    result["checked_at"],
                    result["http_status"],
                    result["sha256"],
                    result["status"],
                    source["id"],
                ),
            )

            conn.execute(
                """
                INSERT INTO assurance.regulatory_checks (
                    id, source_id, checked_at,
                    http_status, content_sha256, status
                )
                VALUES (%s,%s,%s,%s,%s,%s)
                """,
                (
                    uuid4(),
                    source["id"],
                    result["checked_at"],
                    result["http_status"],
                    result["sha256"],
                    result["status"],
                ),
            )

            results.append({
                "source_id": source["id"],
                "http_status": result["http_status"],
                "status": result["status"],
                "retrieval_successful":
                    result["retrieval_successful"],
            })

    return {
        "sources_checked": len(results),
        "successful_retrievals": sum(
            item["retrieval_successful"]
            for item in results
        ),
        "sources": results,
        "legal_change_confirmed": False,
        "compliance_status": "not_determined",
    }


def collect_emissions(conn, job):
    hours = 1
    window_end = job["next_run_at"]
    window_start = window_end - timedelta(hours=hours)

    measurements = query_measurements(
        hours, 10000,
        start=window_start,
        stop=window_end,
    )

    if not measurements:
        return {
            "status": "no_measurements",
            "measurement_count": 0,
        }

    if len(measurements) >= 10000:
        raise RuntimeError("Collection limit reached")

    document = {
        "source": "influxdb",
        "hours": hours,
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "measurement_count": len(measurements),
        "measurements": measurements,
    }

    content = json.dumps(
        document,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()

    if not 1 <= len(content) <= 5242880:
        raise RuntimeError("Evidence size outside supported range")

    digest = hashlib.sha256(content).hexdigest()

    evidence_id = uuid4()

    actor_id = os.environ["AUTOMATION_ACTOR_ID"]

    conn.execute(
        """
        INSERT INTO assurance.evidence (
            id, title, source, media_type,
            content, sha256, collected_by
        )
        VALUES (%s,%s,%s,%s,%s,%s,%s)
        """,
        (
            evidence_id,
            "Scheduled emissions evidence",
            "influxdb_collection",
            "application/json",
            content,
            digest,
            actor_id,
        ),
    )

    conn.execute(
        """
        INSERT INTO assurance.evidence_events (
            id, evidence_id, actor_id,
            event_type, details
        )
        VALUES (%s,%s,%s,%s,%s)
        """,
        (
            uuid4(),
            evidence_id,
            actor_id,
            "evidence_collected",
            Jsonb({
                "sha256": digest,
                "source": "influxdb_collection",
                "collection_mode": "scheduled",
            }),
        ),
    )

    return {
        "status": "evidence_collected",
        "evidence_id": str(evidence_id),
        "sha256": digest,
        "measurement_count": len(measurements),
        "blockchain_anchoring": "queued",
    }


def claim_job():
    with connection() as conn:
        job = conn.execute(
            """
            SELECT *
            FROM assurance.automation_jobs
            WHERE enabled = true
              AND next_run_at <= now()
            ORDER BY next_run_at
            LIMIT 1
            FOR UPDATE SKIP LOCKED
            """
        ).fetchone()

        if job is None:
            return None

        run_id = uuid4()

        conn.execute(
            """
            INSERT INTO assurance.automation_runs
                (id, job_id, status, result)
            VALUES (%s,%s,'running',%s)
            """,
            (
                run_id,
                job["id"],
                Jsonb({
                    "scheduled_at": job["next_run_at"].isoformat()
                }),
            ),
        )

        conn.execute(
            """
            UPDATE assurance.automation_jobs
            SET last_run_at = now(),
                next_run_at = next_run_at
                    + interval_seconds * interval '1 second'
            WHERE id = %s
            """,
            (job["id"],),
        )

        return job, run_id


def finish_run(run_id, status, result, conn=None):
    if conn is None:
        with connection() as owned:
            return finish_run(run_id, status, result, owned)

    updated = conn.execute(
        """
        UPDATE assurance.automation_runs
        SET status = %s,
            result = result || %s,
            finished_at = now()
        WHERE id = %s
          AND status = 'running'
        """,
        (status, Jsonb(result), run_id),
    )

    if updated.rowcount != 1:
        raise RuntimeError("Automation run is no longer active")


def recover_interrupted():
    with connection() as conn:
        interrupted = conn.execute(
            """
            SELECT id, job_id, result
            FROM assurance.automation_runs
            WHERE status = 'running'
            """
        ).fetchall()

        for run in interrupted:
            conn.execute(
                """
                UPDATE assurance.automation_runs
                SET status = 'interrupted',
                    finished_at = now()
                WHERE id = %s
                """,
                (run["id"],),
            )

            conn.execute(
                """
                UPDATE assurance.automation_jobs
                SET next_run_at = LEAST(
                    next_run_at,
                    COALESCE(%s::timestamptz, now())
                )
                WHERE id = %s
                """,
                (
                    run["result"].get("scheduled_at"),
                    run["job_id"],
                ),
            )

    log.info("Recovered %s interrupted runs", len(interrupted))


def run_session():
    # Only one scheduler may operate at a time.
    with connection() as guard:
        guard.autocommit = True
        locked = guard.execute(
            "SELECT pg_try_advisory_lock(150027) AS acquired"
        ).fetchone()

        if not locked["acquired"]:
            raise RuntimeError("Automation worker already active")

        recover_interrupted()

        while True:
            guard.execute("SELECT 1")

            claimed = claim_job()

            if claimed is None:
                time.sleep(10)
                continue

            job, run_id = claimed

            try:
                if job["job_type"] == "regulatory_monitoring":
                    result = monitor_regulations()

                    successful = result["successful_retrievals"]
                    total = result["sources_checked"]

                    if successful == 0:
                        result["retrieval_outcome"] = "failed"
                        finish_run(run_id, "failed", result)
                    else:
                        result["retrieval_outcome"] = (
                            "complete" if successful == total
                            else "partial"
                        )
                        finish_run(run_id, "completed", result)

                elif job["job_type"] == "emissions_collection":
                    with connection() as conn:
                        result = collect_emissions(conn, job)
                        finish_run(
                            run_id, "completed", result, conn
                        )

                else:
                    raise RuntimeError("Unsupported job type")

                log.info("Finished job %s", job["id"])

            except Exception as exc:
                finish_run(
                    run_id,
                    "failed",
                    {"error_type": type(exc).__name__},
                )

                log.error(
                    "Job %s failed: %s",
                    job["id"],
                    type(exc).__name__,
                )


def main():
    from app.workers.recovery import run_resilient

    run_resilient(run_session, psycopg.OperationalError)


if __name__ == "__main__":
    main()
