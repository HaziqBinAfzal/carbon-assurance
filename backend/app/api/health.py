from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import database_is_ready


router = APIRouter(tags=["Health"])


@router.get("/health")
def health():
    """Confirm that the application process is responding."""

    return {
        "service": settings.app_name,
        "status": "healthy",
        "version": settings.app_version,
    }


@router.get("/ready")
def readiness():
    """Confirm that required dependencies are available."""

    database_ready = database_is_ready()

    return JSONResponse(
        status_code=200 if database_ready else 503,
        content={
            "status": "ready" if database_ready else "not_ready",
            "dependencies": {
                "postgresql": (
                    "connected" if database_ready else "unavailable"
                )
            },
        },
    )
