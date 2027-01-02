"""Authenticated, persistent Fabric transaction requests."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from psycopg.types.json import Jsonb

from app.api.audit import connection, actor_value
from app.core.authorization import current_user
from app.services.transactions.policy import (
    validate,
    request_digest,
)


router = APIRouter(
    prefix="/api/blockchain/transactions",
    tags=["Blockchain Transactions"],
)


class TransactionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: str = Field(min_length=1, max_length=32)
    arguments: list[str] = Field(min_length=1, max_length=9)
    idempotency_key: UUID


@router.get("/identity")
def signing_identity(actor=Depends(current_user)):
    actor_id = actor_value(actor, "id")

    with connection() as conn:
        identity = conn.execute(
            """
            SELECT signer_alias, fabric_identity,
                   msp_id, signing_role, enabled
            FROM assurance.blockchain_identities
            WHERE user_id = %s
            """,
            (actor_id,),
        ).fetchone()

    return {
        "identity": identity,
        "signing_enabled": bool(
            identity and identity["enabled"]
        ),
    }


@router.post("", status_code=202)
def submit(payload: TransactionRequest, actor=Depends(current_user)):
    actor_id = actor_value(actor, "id")

    with connection() as conn:
        identity = conn.execute(
            """
            SELECT *
            FROM assurance.blockchain_identities
            WHERE user_id = %s
              AND enabled = true
            """,
            (actor_id,),
        ).fetchone()

        if identity is None:
            raise HTTPException(
                403, "No authorized signing identity"
            )

        if actor_value(actor, "role") != "operator":
            raise HTTPException(
                403, "Transaction access not authorized"
            )

        try:
            validate(
                payload.operation,
                payload.arguments,
                identity["signing_role"],
            )
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

        digest = request_digest(
            actor_id,
            identity["signer_alias"],
            payload.operation,
            payload.arguments,
        )

        request_id = uuid4()

        row = conn.execute(
            """
            INSERT INTO assurance.blockchain_requests (
                id, requested_by, signer_alias,
                operation, arguments, request_sha256,
                idempotency_key
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (
                requested_by, idempotency_key
            ) DO NOTHING
            RETURNING *
            """,
            (
                request_id,
                actor_id,
                identity["signer_alias"],
                payload.operation,
                Jsonb(payload.arguments),
                digest,
                payload.idempotency_key,
            ),
        ).fetchone()

        if row is None:
            row = conn.execute(
                """
                SELECT *
                FROM assurance.blockchain_requests
                WHERE requested_by = %s
                  AND idempotency_key = %s
                """,
                (actor_id, payload.idempotency_key),
            ).fetchone()

            if row["request_sha256"].strip() != digest:
                raise HTTPException(
                    409, "Idempotency key already used"
                )

            return row

        conn.execute(
            """
            INSERT INTO assurance.blockchain_request_events (
                request_id, event_type, details
            )
            VALUES (%s,'request_queued',%s)
            """,
            (
                request_id,
                Jsonb({"request_sha256": digest}),
            ),
        )

        return row


@router.get("")
def list_requests(actor=Depends(current_user)):
    with connection() as conn:
        return conn.execute(
            """
            SELECT *
            FROM assurance.blockchain_requests
            WHERE requested_by = %s
               OR %s = 'administrator'
            ORDER BY created_at DESC
            LIMIT 100
            """,
            (
                actor_value(actor, "id"),
                actor_value(actor, "role"),
            ),
        ).fetchall()


@router.get("/{request_id}")
def read_request(request_id: UUID, actor=Depends(current_user)):
    with connection() as conn:
        row = conn.execute(
            """
            SELECT *
            FROM assurance.blockchain_requests
            WHERE id = %s
              AND (
                  requested_by = %s
                  OR %s = 'administrator'
              )
            """,
            (
                request_id,
                actor_value(actor, "id"),
                actor_value(actor, "role"),
            ),
        ).fetchone()

        if row is None:
            raise HTTPException(404, "Transaction request not found")

        events = conn.execute(
            """
            SELECT event_type, details, occurred_at
            FROM assurance.blockchain_request_events
            WHERE request_id = %s
            ORDER BY occurred_at
            """,
            (request_id,),
        ).fetchall()

        return {**row, "events": events}
