from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import psycopg

from app.api.health import router as health_router
from app.api.auth import router as auth_router
from app.api.administration import router as administration_router
from app.core.config import settings


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Carbon credit and ESG data verification platform."
    ),
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(administration_router)


@app.exception_handler(psycopg.Error)
async def database_error(
    request: Request,
    exception: psycopg.Error,
):
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database operation unavailable"
        },
    )
