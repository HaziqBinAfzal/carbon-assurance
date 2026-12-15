from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from typing import Literal

from app.api.auth import check_origin
from app.core.authorization import require_roles, require_period
from app.services.reporting.submission_store import prepare, advance

router = APIRouter(tags=["Regulatory submission simulation"])


class Preparation(BaseModel):
    report_id: str
    destination: Literal["SEC", "EU-CSRD"]


class Action(BaseModel):
    action: Literal[
        "approve", "cancel", "simulate_submit",
        "acknowledge", "reject"
    ]


@router.post("/api/periods/{period_id}/submissions")
def prepare_submission(
    period_id: str,
    body: Preparation,
    request: Request,
    user=Depends(require_roles("sustainability")),
):
    check_origin(request)
    require_period(period_id, user)

    try:
        return prepare(
            period_id, body.report_id,
            body.destination, user["id"], "sustainability",
        )
    except LookupError as error:
        raise HTTPException(404, str(error))
    except PermissionError as error:
        raise HTTPException(403, str(error))
    except ValueError as error:
        raise HTTPException(409, str(error))


@router.post(
    "/api/periods/{period_id}/submissions/{submission_id}/actions"
)
def submission_action(
    period_id: str,
    submission_id: str,
    body: Action,
    request: Request,
    user=Depends(require_roles("sustainability", "verifier")),
):
    check_origin(request)
    require_period(period_id, user)

    try:
        return advance(
            period_id, submission_id, body.action,
            user["id"], user["role"],
        )
    except LookupError as error:
        raise HTTPException(404, str(error))
    except PermissionError as error:
        raise HTTPException(403, str(error))
    except ValueError as error:
        raise HTTPException(409, str(error))


from app.services.reporting.submission_store import history


@router.get(
    "/api/periods/{period_id}/submissions/{submission_id}"
)
def submission_history(
    period_id: str,
    submission_id: str,
    user=Depends(require_roles(
        "sustainability", "verifier", "auditor"
    )),
):
    require_period(period_id, user)

    try:
        return history(period_id, submission_id)
    except LookupError as error:
        raise HTTPException(404, str(error))
