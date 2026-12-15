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
)


from app.services.intelligence.orchestration import (
    prepare_verification,
)

from app.services.intelligence.confirmations import (
    ConfirmationRejected,
    consume_confirmation,
)

from app.services.intelligence.login_binding import (
    fingerprint_login,
    LoginSessionRejected,
)

from app.services.intelligence.planner import (
    PlannerUnavailable,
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


async def read_evidence(request):
    """Read bounded, uncompressed CSV evidence."""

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

    return bytes(raw)


def request_context(request):
    check_origin(request)

    login_hash = fingerprint_login(
        request.cookies.get("carbon_session")
    )

    instruction = request.headers.get(
        "x-veridian-instruction", ""
    )

    filename = request.headers.get(
        "x-veridian-filename", ""
    )

    return login_hash, instruction, filename


@router.post("/{session_id}/plan")
async def plan_session(
    session_id: UUID,
    request: Request,
    user=Depends(authorized),
):
    try:
        login_hash, instruction, filename = (
            request_context(request)
        )

        raw = await read_evidence(request)

        return await run_in_threadpool(
            prepare_verification,
            user["id"],
            session_id,
            login_hash,
            instruction,
            filename,
            raw,
            workflow_id=request.headers.get(
                "x-veridian-workflow"
            ),
        )

    except SessionNotFound as exc:
        raise HTTPException(
            404, "Session not found"
        ) from exc

    except LoginSessionRejected as exc:
        raise HTTPException(
            401, "Invalid or revoked login"
        ) from exc

    except ConfirmationRejected as exc:
        raise HTTPException(
            403, "Planning authorization rejected"
        ) from exc

    except PlannerUnavailable as exc:
        raise HTTPException(
            503, "Local intelligence unavailable"
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            422, "Invalid instruction or evidence"
        ) from exc


@router.post("/{session_id}/execute", status_code=201)
async def execute_session(
    session_id: UUID,
    request: Request,
    user=Depends(authorized),
):
    try:
        login_hash, instruction, filename = (
            request_context(request)
        )

        token = request.headers.get(
            "x-veridian-confirmation", ""
        )

        if not token:
            raise HTTPException(
                422, "Confirmation token required"
            )

        raw = await read_evidence(request)

        return await run_in_threadpool(
            consume_confirmation,
            user["id"],
            session_id,
            token,
            instruction,
            filename,
            raw,
            login_hash=login_hash,
        )

    except SessionNotFound as exc:
        raise HTTPException(
            404, "Session not found"
        ) from exc

    except LoginSessionRejected as exc:
        raise HTTPException(
            401, "Invalid or revoked login"
        ) from exc

    except ConfirmationRejected as exc:
        raise HTTPException(
            409, "Confirmation invalid or no longer usable"
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            422, "Invalid instruction or evidence"
        ) from exc


@router.post("/{session_id}/verify")
async def legacy_verify(
    session_id: UUID,
    request: Request,
    user=Depends(authorized),
):
    check_origin(request)

    raise HTTPException(
        410,
        "Direct verification disabled. Use plan and execute.",
    )


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


@router.post('/{session_id}/chat')
def chat_session(session_id: UUID, body: ChatRequest, request: Request,
                 user=Depends(authorized)):
    from app.services.intelligence.conversation import chat

    check_origin(request)
    try:
        login_hash = fingerprint_login(request.cookies.get('carbon_session'))
        return chat(user['id'], session_id, login_hash, body.message)
    except SessionNotFound as exc:
        raise HTTPException(404, 'Session not found') from exc
    except LoginSessionRejected as exc:
        raise HTTPException(401, 'Invalid or revoked login') from exc
    except ConfirmationRejected as exc:
        raise HTTPException(403, 'Chat authorization rejected') from exc
    except PlannerUnavailable as exc:
        raise HTTPException(503, 'Local intelligence unavailable') from exc
    except ValueError as exc:
        raise HTTPException(422, 'Invalid message') from exc


@router.get("/{session_id}/runs/{run_id}/analysis")
def retrieve_intelligence_analysis(
    session_id: UUID,
    run_id: UUID,
    user=Depends(authorized),
):
    from app.services.intelligence.analysis_repository import (
        get_run_analysis,
        AnalysisIntegrityError,
    )

    try:
        return get_run_analysis(
            user["id"], session_id, run_id
        )

    except SessionNotFound as exc:
        raise HTTPException(
            404, "Verification not found"
        ) from exc

    except AnalysisIntegrityError as exc:
        raise HTTPException(
            409, "Analysis integrity validation failed"
        ) from exc


@router.post("/{session_id}/runs/{run_id}/analysis")
def generate_intelligence_analysis(
    session_id: UUID,
    run_id: UUID,
    request: Request,
    user=Depends(authorized),
):
    from app.services.intelligence.analysis_repository import (
        generate_run_analysis,
        AnalysisIntegrityError,
    )

    check_origin(request)

    try:
        login_hash = fingerprint_login(
            request.cookies.get("carbon_session")
        )

        return generate_run_analysis(
            user["id"],
            session_id,
            run_id,
            login_hash,
        )

    except SessionNotFound as exc:
        raise HTTPException(
            404, "Verification not found"
        ) from exc

    except LoginSessionRejected as exc:
        raise HTTPException(
            401, "Invalid or revoked login"
        ) from exc

    except ConfirmationRejected as exc:
        raise HTTPException(
            403, "Analysis authorization rejected"
        ) from exc

    except AnalysisIntegrityError as exc:
        raise HTTPException(
            409, "Analysis integrity validation failed"
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            422, "Invalid verification analysis"
        ) from exc
