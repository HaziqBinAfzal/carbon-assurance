from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)

from fastapi.responses import PlainTextResponse

from app.api.auth import check_origin

from app.core.authorization import (
    require_roles,
    require_period,
)

from app.services.audit.signatures import (
    sign_snapshot,
    get_signed_package,
    verify_package,
    load_private_key,
    public_key_pem,
)


router = APIRouter(tags=["Evidence signatures"])


@router.post(
    "/api/periods/{period_id}/evidence/{snapshot_id}/sign"
)
def sign(
    period_id: str,
    snapshot_id: str,
    request: Request,
    user=Depends(require_roles("sustainability")),
):

    check_origin(request)

    require_period(period_id, user)

    try:
        return sign_snapshot(
            period_id,
            snapshot_id,
            user["id"],
        )

    except LookupError as error:
        raise HTTPException(404, str(error))

    except ValueError as error:
        raise HTTPException(409, str(error))


@router.get(
    "/api/periods/{period_id}/evidence/{snapshot_id}/signed"
)
def signed_evidence(
    period_id: str,
    snapshot_id: str,
    user=Depends(require_roles(
        "sustainability",
        "verifier",
        "auditor",
    )),
):

    require_period(period_id, user)

    package = get_signed_package(
        period_id,
        snapshot_id,
    )

    if package is None:
        raise HTTPException(
            404,
            "Signed evidence not found",
        )

    return {
        "package": package,
        "verification": verify_package(
            package,
            load_private_key().public_key(),
        ),
        "independently_assured": False,
    }


@router.get("/api/audit/public-key")
def public_key(
    user=Depends(require_roles(
        "sustainability",
        "verifier",
        "auditor",
    )),
):

    pem = public_key_pem(
        load_private_key().public_key()
    )

    return PlainTextResponse(
        pem.decode("ascii"),
        headers={"Cache-Control": "no-store"},
    )
