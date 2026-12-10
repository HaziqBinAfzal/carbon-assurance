import hashlib
import json

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect
from app.core.security import audit


def digest_payload(payload):
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    return hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()


def reserve(request_id, user, payload):
    fingerprint = digest_payload(payload)

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                INSERT INTO blockchain_transaction_requests (
                    request_id,
                    actor_id,
                    actor_role,
                    registry,
                    operation,
                    payload_hash,
                    payload,
                    status
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s, 'PENDING'
                )
                ON CONFLICT (request_id) DO NOTHING
                RETURNING *
            """, (
                request_id,
                str(user["id"]),
                user["role"],
                payload["registry"],
                payload["operation"],
                fingerprint,
                Jsonb(payload),
            ))

            created = cur.fetchone()

            if created:
                audit(
                    cur,
                    str(user["id"]),
                    "blockchain_transaction_requested",
                    str(request_id),
                    "pending",
                )

                return True, created

            cur.execute("""
                SELECT *
                FROM blockchain_transaction_requests
                WHERE request_id = %s
            """, (request_id,))

            existing = cur.fetchone()

            if (
                existing["actor_id"] != str(user["id"])
                or existing["payload_hash"] != fingerprint
            ):
                return False, None

            return False, existing


def complete(request_id, user, result):
    status = result["status"]

    if status not in {
        "COMMITTED",
        "NOT_SUBMITTED",
        "INVALID",
        "UNKNOWN",
    }:
        raise ValueError("Invalid transaction outcome")

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                UPDATE blockchain_transaction_requests
                SET status = %s,
                    transaction_id = %s,
                    response = %s,
                    completed_at = CURRENT_TIMESTAMP
                WHERE request_id = %s
                    AND actor_id = %s
                    AND status = 'PENDING'
                RETURNING *
            """, (
                status,
                result.get("transactionId"),
                Jsonb(result),
                request_id,
                str(user["id"]),
            ))

            record = cur.fetchone()

            if not record:
                raise RuntimeError(
                    "Transaction receipt update failed"
                )

            audit(
                cur,
                str(user["id"]),
                "blockchain_transaction_result",
                str(request_id),
                status.lower(),
            )

            return record


def get_request(request_id, actor_id):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT *
                FROM blockchain_transaction_requests
                WHERE request_id = %s
                    AND actor_id = %s
            """, (
                request_id,
                str(actor_id),
            ))

            return cur.fetchone()


def recent_requests(actor_id):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT *
                FROM blockchain_transaction_requests
                WHERE actor_id = %s
                ORDER BY created_at DESC
                LIMIT 100
            """, (str(actor_id),))

            return cur.fetchall()
