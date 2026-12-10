from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)

from fastapi.responses import Response

from app.api.auth import check_origin
from app.core.database import connect
from app.core.security import audit

from app.core.authorization import (
    require_roles,
    require_period,
)

from app.services.audit.evidence import canonical_bytes

from app.services.audit.signatures import load_private_key

from app.services.reporting.archive import (
    archive_report,
    get_report,
    list_reports,
    verify_report,
)

from app.services.reporting.pdf_export import generate_pdf


router = APIRouter(tags=["Signed disclosure archive"])


access = require_roles(
    "sustainability", "verifier", "auditor"
)


def log(actor, event, resource, outcome):

    with connect() as conn:
        with conn.cursor() as cur:

            audit(
                cur, actor, event, resource, outcome
            )


def verified_record(period_id, report_id):

    record = get_report(period_id, report_id)

    if record is None:
        raise HTTPException(404, "Report not found")

    if not verify_report(
        record,
        load_private_key().public_key(),
    ):

        raise HTTPException(
            409,
            "Report integrity verification failed",
        )

    return record


@router.post("/api/periods/{period_id}/reports/archive")
def archive(
    period_id: str,
    request: Request,
    snapshot_id: str | None = None,
    user=Depends(require_roles(
        "sustainability", "verifier"
    )),
):

    check_origin(request)

    require_period(period_id, user)

    try:

        return archive_report(
            period_id,
            user["id"],
            snapshot_id,
        )

    except LookupError as error:
        raise HTTPException(404, str(error))

    except ValueError as error:
        raise HTTPException(409, str(error))


@router.get("/api/periods/{period_id}/reports")
def reports(
    period_id: str,
    user=Depends(access),
):

    require_period(period_id, user)

    return list_reports(period_id)


@router.get("/api/periods/{period_id}/reports/{report_id}")
def detail(
    period_id: str,
    report_id: str,
    user=Depends(access),
):

    require_period(period_id, user)

    return {
        "record": verified_record(period_id, report_id),
        "signature_verified": True,
        "independently_assured": False,
    }


@router.get(
    "/api/periods/{period_id}/reports/{report_id}/download/{format}"
)
def download(
    period_id: str,
    report_id: str,
    format: str,
    user=Depends(access),
):

    require_period(period_id, user)

    if format not in ("pdf", "json"):

        raise HTTPException(
            400, "Unsupported export format"
        )

    record = verified_record(period_id, report_id)

    if format == "pdf":

        content = generate_pdf(record)
        media_type = "application/pdf"

    else:

        content = canonical_bytes(record)
        media_type = "application/json"

    log(
        user["id"],
        f"disclosure_{format}_download",
        report_id,
        "success",
    )

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition":
                f'attachment; filename="{report_id}.{format}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
