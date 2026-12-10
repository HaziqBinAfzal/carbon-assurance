"""Authenticated intelligence session endpoints."""

from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.api.auth import check_origin
from app.core.authorization import require_roles

from app.services.intelligence.evidence_ingestion import (
    MAX_BYTES,
)

from app.services.intelligence.repository import (
    SessionNotFound,
    create_session,
    list_sessions,
    get_session,
    execute_verification,
)


router = APIRouter(
    prefix="/api/intelligence/sessions",
    tags=["intelligence-sessions"],
)

authorized = require_roles(
    "sustainability",
    "verifier",
)


class SessionCreate(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=200,
    )


@router.post("", status_code=201)
def new_session(
    body: SessionCreate,
    request: Request,
    user=Depends(authorized),
):
    check_origin(request)

    try:
        return create_session(
            user["id"],
            body.title,
        )
    except ValueError as exc:
        raise HTTPException(
            422, str(exc)
        ) from exc


@router.get("")
def sessions(user=Depends(authorized)):
    return {
        "sessions": list_sessions(user["id"])
    }


@router.get("/{session_id}")
def session_details(
    session_id: UUID,
    user=Depends(authorized),
):
    try:
        return get_session(
            user["id"],
            session_id,
        )
    except SessionNotFound as exc:
        raise HTTPException(
            404, "Session not found"
        ) from exc


@router.post("/{session_id}/verify", status_code=201)
async def verify_session(
    session_id: UUID,
    request: Request,
    user=Depends(authorized),
):
    check_origin(request)

    media_type = (
        request.headers.get("content-type", "")
        .split(";", 1)[0]
        .strip()
        .lower()
    )

    if media_type != "text/csv":
        raise HTTPException(
            415, "Expected text/csv evidence"
        )

    encoding = request.headers.get(
        "content-encoding", "identity"
    ).strip().lower()

    if encoding != "identity":
        raise HTTPException(
            415, "Compressed evidence is not supported"
        )

    instruction = request.headers.get(
        "x-veridian-instruction", ""
    )

    filename = request.headers.get(
        "x-veridian-filename", ""
    )

    if not instruction.strip():
        raise HTTPException(
            422, "Instruction is required"
        )

    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            422, "CSV filename is required"
        )

    length = request.headers.get("content-length")

    if length is not None:
        try:
            size = int(length)
        except ValueError as exc:
            raise HTTPException(
                400, "Invalid content length"
            ) from exc

        if size < 0:
            raise HTTPException(
                400, "Invalid content length"
            )

        if size > MAX_BYTES:
            raise HTTPException(
                413, "Evidence exceeds 1 MiB"
            )

    raw = bytearray()

    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_BYTES:
            raise HTTPException(
                413, "Evidence exceeds 1 MiB"
            )

        raw.extend(chunk)

    try:
        return await run_in_threadpool(
            execute_verification,
            user["id"],
            session_id,
            instruction,
            filename,
            bytes(raw),
        )

    except SessionNotFound as exc:
        raise HTTPException(
            404, "Session not found"
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            422, str(exc)
        ) from exc
