"""Restricted Fabric transaction execution worker."""

import json
import logging
import os
import subprocess
import time

from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.services.transactions.certificates import verify_certificate

from app.services.transactions.policy import (
    validate,
    request_digest,
)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("blockchain-signer")

SIGNERS = {
    "operator-a": ("Org1MSP", "operator"),
    "operator-b": ("Org1MSP", "operator"),
    "verifier": ("Org2MSP", "verifier"),
    "registry": ("Org2MSP", "registry"),
}


def connection():
    return psycopg.connect(
        os.environ["DATABASE_URL"],
        row_factory=dict_row,
        connect_timeout=5,
    )


def event(conn, request_id, event_type, details):
    conn.execute(
        """
        INSERT INTO assurance.blockchain_request_events (
            request_id, event_type, details
        )
        VALUES (%s,%s,%s)
        """,
        (request_id, event_type, Jsonb(details)),
    )


def claim():
    with connection() as conn:
        row = conn.execute(
            """
            SELECT *
            FROM assurance.blockchain_requests
            WHERE status = 'pending'
            ORDER BY created_at
            LIMIT 1
            FOR UPDATE SKIP LOCKED
            """
        ).fetchone()

        if row is None:
            return None

        conn.execute(
            """
            UPDATE assurance.blockchain_requests
            SET status = 'processing',
                started_at = now()
            WHERE id = %s
            """,
            (row["id"],),
        )

        event(
            conn,
            row["id"],
            "execution_started",
            {},
        )

        return row


def finish(row, status, receipt):
    with connection() as conn:
        updated = conn.execute(
            """
            UPDATE assurance.blockchain_requests
            SET status = %s,
                receipt = %s,
                transaction_id = %s,
                finished_at = now()
            WHERE id = %s
              AND status = 'processing'
            """,
            (
                status,
                Jsonb(receipt),
                receipt.get("transaction_id"),
                row["id"],
            ),
        )

        if updated.rowcount != 1:
            raise RuntimeError("Invalid request state")

        event(
            conn,
            row["id"],
            status,
            receipt,
        )


def authorize(row):
    with connection() as conn:
        identity = conn.execute(
            """
            SELECT i.*
            FROM assurance.blockchain_identities i
            JOIN assurance.users u
                ON u.id = i.user_id
            WHERE i.user_id = %s
              AND i.enabled = true
              AND u.is_active = true
              AND u.role = 'operator'
            """,
            (row["requested_by"],),
        ).fetchone()

    if identity is None:
        raise PermissionError("Identity unavailable")

    alias = row["signer_alias"]

    if alias != identity["signer_alias"]:
        raise PermissionError("Identity mapping changed")

    if alias not in SIGNERS:
        raise PermissionError("Signer not configured")

    if SIGNERS[alias] != (
        identity["msp_id"],
        identity["signing_role"],
    ):
        raise PermissionError("Signer policy mismatch")

    validate(
        row["operation"],
        row["arguments"],
        identity["signing_role"],
    )

    expected = request_digest(
        row["requested_by"],
        alias,
        row["operation"],
        row["arguments"],
    )

    if expected != row["request_sha256"].strip():
        raise PermissionError("Request integrity mismatch")

    verify_certificate(
        Path("/opt/fabric-signers") / alias / "msp",
        identity["certificate_sha256"],
    )

    return identity


def execute(row, identity):
    alias = identity["signer_alias"]
    root = Path("/opt/fabric-signers")
    msp_path = root / alias / "msp"

    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "FABRIC_MSP_ID": identity["msp_id"],
        "FABRIC_MSP_PATH": str(msp_path),
        "FABRIC_PEER_ENDPOINT": "peer0.org2.example.com:9051",
        "FABRIC_PEER_NAME": "peer0.org2.example.com",
        "FABRIC_TLS_CERT": "/opt/carbon-gateway/peer-tls.pem",
        "FABRIC_CHANNEL": "carbon-assurance",
        "FABRIC_CHAINCODE": "carbon",
    }

    try:
        result = subprocess.run(
            [
                "/opt/carbon-gateway/carbon-gateway",
                row["operation"],
                *row["arguments"],
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=110,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "review_required", {
            "reason": "gateway_execution_uncertain",
            "automatic_retry": False,
        }

    if result.returncode != 0:
        return "review_required", {
            "reason": "gateway_operation_unsuccessful",
            "automatic_retry": False,
        }

    try:
        receipt = json.loads(result.stdout)
    except json.JSONDecodeError:
        receipt = None

    if not isinstance(receipt, dict):
        return "review_required", {
            "reason": "invalid_gateway_receipt",
            "automatic_retry": False,
        }

    if (
        receipt.get("status") == "VALID"
        and receipt.get("transaction_id")
    ):
        return "committed", receipt

    return "review_required", {
        "reason": "commit_not_confirmed",
        "gateway_receipt": receipt,
        "automatic_retry": False,
    }


def recover():
    with connection() as conn:
        rows = conn.execute(
            """
            UPDATE assurance.blockchain_requests
            SET status = 'review_required',
                finished_at = now(),
                receipt = %s
            WHERE status = 'processing'
            RETURNING id
            """,
            (
                Jsonb({
                    "reason": "worker_interrupted",
                    "automatic_retry": False,
                }),
            ),
        ).fetchall()

        for row in rows:
            event(
                conn,
                row["id"],
                "review_required",
                {"reason": "worker_interrupted"},
            )

        log.info("Recovered %s interrupted requests", len(rows))


def run_session():
    with connection() as guard:
        guard.autocommit = True

        locked = guard.execute(
            "SELECT pg_try_advisory_lock(160027) AS acquired"
        ).fetchone()

        if not locked["acquired"]:
            raise RuntimeError("Signing worker already active")

        recover()

        while True:
            guard.execute("SELECT 1")

            row = claim()

            if row is None:
                time.sleep(3)
                continue

            try:
                identity = authorize(row)

            except (PermissionError, ValueError):
                finish(
                    row,
                    "rejected",
                    {"reason": "authorization_or_validation_failed"},
                )
                continue

            status, receipt = execute(row, identity)

            finish(row, status, receipt)

            log.info(
                "Request %s finished with status %s",
                row["id"],
                status,
            )


def main():
    from app.workers.recovery import run_resilient

    run_resilient(run_session, psycopg.OperationalError)


if __name__ == "__main__":
    main()
