from app.services.audit.trust import verification_public_key

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from app.core.database import connect
from app.core.security import audit

from app.core.authorization import (
    require_roles,
    require_period,
)

from app.services.audit.evidence import canonical_bytes

from app.services.audit.signatures import (
    get_signed_package,
    verify_package,
)


router = APIRouter(tags=["Secure audit exports"])


def record_access(actor, snapshot_id, outcome):

    with connect() as conn:
        with conn.cursor() as cur:
            audit(
                cur,
                actor,
                "signed_evidence_download",
                snapshot_id,
                outcome,
            )


@router.get(
    "/api/periods/{period_id}/evidence/{snapshot_id}/download"
)
def download_evidence(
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

        record_access(
            user["id"], snapshot_id, "not_found"
        )

        raise HTTPException(
            404, "Signed evidence not found"
        )

    result = verify_package(
        package,
        verification_public_key(),
    )

    if not result["verified"]:

        record_access(
            user["id"], snapshot_id, "integrity_failed"
        )

        raise HTTPException(
            409, "Evidence integrity verification failed"
        )

    snapshot = package["snapshot"]

    export = {
        "snapshot": {
            name: snapshot[name]
            for name in (
                "id",
                "period_id",
                "content_sha256",
                "evidence",
            )
        },
        "signature": package["signature"],
    }

    record_access(
        user["id"], snapshot_id, "success"
    )

    return Response(
        content=canonical_bytes(export),
        media_type="application/json",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{snapshot_id}.json"'
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
