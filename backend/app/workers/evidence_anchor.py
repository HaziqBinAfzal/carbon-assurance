import hashlib
import json
import logging
import os
import subprocess
import time

import psycopg
from psycopg.rows import dict_row

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

log = logging.getLogger("evidence-anchor")

DATABASE_URL = os.environ["DATABASE_URL"]
GATEWAY = os.environ["FABRIC_GATEWAY_BINARY"]


def gateway(*args):
    result = subprocess.run(
        [GATEWAY, *args],
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )

    if result.returncode:
        raise RuntimeError(result.stderr.strip())

    return json.loads(result.stdout)


def claim_job():
    with psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
    ) as conn:

        return conn.execute(
            """
            WITH candidate AS (
                SELECT evidence_id
                FROM assurance.evidence_anchor_jobs
                WHERE (
                    status IN ('pending', 'retry_required')
                    AND next_attempt_at <= now()
                ) OR (
                    status = 'processing'
                    AND updated_at < now() - interval '10 minutes'
                )
                ORDER BY created_at
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE assurance.evidence_anchor_jobs j
            SET status = 'processing',
                attempts = attempts + 1,
                updated_at = now()
            FROM candidate c
            WHERE j.evidence_id = c.evidence_id
            RETURNING j.evidence_id, j.attempts
            """
        ).fetchone()


def finish(job, status, transaction_id=None, error=None):
    delay = min(3600, 2 ** min(job["attempts"], 11))

    with psycopg.connect(DATABASE_URL) as conn:
        result = conn.execute(
            """
            UPDATE assurance.evidence_anchor_jobs
            SET status = %s,
                transaction_id = %s,
                last_error = %s,
                updated_at = now(),
                next_attempt_at =
                    now() + (%s * interval '1 second')
            WHERE evidence_id = %s
              AND attempts = %s
              AND status = 'processing'
            """,
            (
                status,
                transaction_id,
                error,
                delay,
                job["evidence_id"],
                job["attempts"],
            ),
        )

        if result.rowcount != 1:
            log.warning("Job ownership changed")


def process(job):
    evidence_id = str(job["evidence_id"])

    with psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
    ) as conn:

        evidence = conn.execute(
            """
            SELECT id, content, sha256
            FROM assurance.evidence
            WHERE id = %s
            """,
            (evidence_id,),
        ).fetchone()

    if evidence is None:
        finish(job, "integrity_failed", error="Evidence missing")
        return

    digest = hashlib.sha256(
        bytes(evidence["content"])
    ).hexdigest()

    if digest != evidence["sha256"].strip():
        finish(
            job,
            "integrity_failed",
            error="Stored evidence digest mismatch",
        )
        return

    try:
        anchor = gateway("read-anchor", evidence_id)

    except RuntimeError as exc:
        if "evidence anchor not found" not in str(exc):
            raise

        receipt = gateway(
            "anchor-evidence",
            evidence_id,
            digest,
        )

        if receipt.get("status") != "VALID":
            raise RuntimeError("Anchor transaction not valid")

        anchor = gateway("read-anchor", evidence_id)

    if str(anchor.get("evidence_id", "")).lower() != evidence_id:
        raise RuntimeError("Ledger evidence identifier mismatch")

    if anchor.get("sha256") != digest:
        finish(
            job,
            "integrity_failed",
            error="Blockchain evidence digest mismatch",
        )
        return

    transaction_id = anchor.get("transaction_id")

    if not transaction_id:
        raise RuntimeError("Missing anchor transaction ID")

    finish(job, "anchored", transaction_id)

    log.info("Evidence %s anchored", evidence_id)


def main():
    log.info("Evidence anchoring worker started")

    while True:
        job = None

        try:
            job = claim_job()

            if job is None:
                time.sleep(5)
                continue

            process(job)

        except Exception as exc:
            log.error(
                "Anchoring operation failed: %s",
                type(exc).__name__,
            )

            if job is not None:
                try:
                    finish(
                        job,
                        "retry_required",
                        error=type(exc).__name__,
                    )
                except Exception:
                    log.exception("Unable to update queue")

            time.sleep(5)


if __name__ == "__main__":
    main()
