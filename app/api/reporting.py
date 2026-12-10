from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)

from app.api.auth import check_origin

from app.core.database import connect
from app.core.security import audit

from app.core.authorization import (
    require_roles,
    require_period,
)

from app.services.reporting.disclosure import (
    generate_report,
)


router = APIRouter(tags=["Climate disclosure reporting"])


@router.post("/api/periods/{period_id}/reports/generate")
def report(
    period_id: str,
    request: Request,
    snapshot_id: str | None = None,
    user=Depends(require_roles(
        "sustainability", "verifier", "auditor"
    )),
):

    check_origin(request)

    require_period(period_id, user)

    try:

        result = generate_report(
            period_id,
            snapshot_id,
        )

    except LookupError as error:
        raise HTTPException(404, str(error))

    except ValueError as error:
        raise HTTPException(409, str(error))

    with connect() as conn:
        with conn.cursor() as cur:

            audit(
                cur,
                user["id"],
                "climate_disclosure_generated",
                result["report_id"],
                "success",
            )

    return result
