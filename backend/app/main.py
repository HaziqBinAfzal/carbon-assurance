from app.api.architecture import router as architecture_router
from app.api.transactions import router as transactions_router
from app.api.runtime import router as runtime_router
from app.api.automation import router as automation_router
from app.api.analysis import router as analysis_router
from app.api.regulatory import router as regulatory_router
from app.api.esg import router as esg_router
from app.api.audit import router as audit_router
from app.api.intelligence import router as intelligence_router
from app.api.emissions import router as emissions_router
from app.api.blockchain import router as blockchain_router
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
app.include_router(blockchain_router)
app.include_router(emissions_router)
app.include_router(intelligence_router)
app.include_router(audit_router)
app.include_router(esg_router)
app.include_router(regulatory_router)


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

app.include_router(analysis_router)

app.include_router(automation_router)

app.include_router(runtime_router)

app.include_router(transactions_router)

app.include_router(architecture_router)
