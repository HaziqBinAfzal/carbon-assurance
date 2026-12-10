from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from starlette.concurrency import run_in_threadpool

from app.core.authorization import require_roles
from app.api.auth import check_origin

from app.services.intelligence.evidence_ingestion import (
    MAX_BYTES,
    EvidenceValidationError,
    verify_electricity_csv,
)


router = APIRouter(
    prefix="/api/intelligence",
    tags=["intelligence"],
)


@router.post("/verify/electricity")
async def verify_electricity(
    request: Request,
    user=Depends(
        require_roles("sustainability", "verifier")
    ),
):
    check_origin(request)

    content_type = (
        request.headers.get("content-type", "")
        .split(";", 1)[0]
        .strip()
        .lower()
    )

    if content_type != "text/csv":
        raise HTTPException(
            status_code=415,
            detail="Expected text/csv evidence",
        )

    encoding = request.headers.get(
        "content-encoding", "identity"
    ).strip().lower()

    if encoding != "identity":
        raise HTTPException(
            status_code=415,
            detail="Compressed evidence is not supported",
        )

    content_length = request.headers.get(
        "content-length"
    )

    if content_length is not None:
        try:
            length = int(content_length)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid content length",
            )

        if length < 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid content length",
            )

        if length > MAX_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Evidence exceeds 1 MiB",
            )

    raw = bytearray()

    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Evidence exceeds 1 MiB",
            )

        raw.extend(chunk)

    try:
        result = await run_in_threadpool(
            verify_electricity_csv,
            bytes(raw),
        )

    except EvidenceValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    return result
