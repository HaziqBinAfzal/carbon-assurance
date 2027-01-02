"""Authenticated backend execution statistics."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.api.audit import connection
from app.core.authorization import require_roles
from app.services.architecture.runtime import runtime_statistics


router = APIRouter(
    prefix="/api/architecture",
    tags=["Architecture"],
    dependencies=[
        Depends(require_roles("administrator"))
    ],
)


@router.get("/runtime")
def runtime():
    with connection() as conn:
        return {
            "observed_at": datetime.now(timezone.utc),
            "source": "persistent_backend_records",
            "statistics": runtime_statistics(conn),
            "distributed_tracing_enabled": False,
        }
