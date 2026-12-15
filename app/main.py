import logging

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

from app.core.database import connect

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Carbon Assurance Platform",
    description="Manufacturing carbon accounting and assurance",
    version="0.1.0",
)


@app.get("/health")
def health():
    return {
        "service": "carbon-assurance",
        "status": "healthy",
    }


@app.get("/ready")
def readiness():
    try:
        with connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()

        return {
            "status": "ready",
            "database": "connected",
        }

    except Exception:
        logger.exception("Database readiness check failed")

        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "database": "unavailable",
            },
        )



from pathlib import Path
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static",
)



from pathlib import Path
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static",
)


@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE_DIR / "templates" / "workspace.html").read_text(
        encoding="utf-8"
    )


from app.api.periods import router as periods_router

app.include_router(periods_router)

from app.api.analysis import router as analysis_router

app.include_router(analysis_router)

from app.api.auth import router as auth_router

app.include_router(auth_router)


from fastapi import Request


@app.middleware("http")
async def prevent_sensitive_caching(
    request: Request, call_next
):
    response = await call_next(request)

    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"

    return response


from app.api.reviews import router as reviews_router

app.include_router(reviews_router)


@app.get("/login", response_class=HTMLResponse)
def login_page():
    return (
        BASE_DIR / "templates" / "login.html"
    ).read_text(encoding="utf-8")


from app.api.telemetry import router as telemetry_router

app.include_router(telemetry_router)


from app.api.ml import router as ml_router

app.include_router(ml_router)


from app.api.anomalies import router as anomalies_router

app.include_router(anomalies_router)


from app.api.esg import router as esg_router

app.include_router(esg_router)


from app.api.benchmarks import router as benchmarks_router

app.include_router(benchmarks_router)


from app.api.nlp import router as nlp_router

app.include_router(nlp_router)


from app.api.blockchain import router as blockchain_router
app.include_router(blockchain_router)


from app.api.blockchain_transactions import router as blockchain_transactions_router
app.include_router(blockchain_transactions_router)


from app.api.evidence import router as evidence_router

app.include_router(evidence_router)


from app.api.signatures import router as signature_router

app.include_router(signature_router)


from app.api.audit_export import router as audit_export_router

app.include_router(audit_export_router)


from app.api.compliance import router as compliance_router

app.include_router(compliance_router)


from app.api.reporting import router as reporting_router

app.include_router(reporting_router)


from app.api.report_archive import router as report_archive_router

app.include_router(report_archive_router)


from app.api.intelligence import router as intelligence_router

app.include_router(intelligence_router)


from app.api.intelligence_sessions import (
    router as intelligence_sessions_router,
)

app.include_router(intelligence_sessions_router)


from app.api.submissions import router as submissions_router

app.include_router(submissions_router)


from app.api.control_center import router as control_center_router

app.include_router(control_center_router)


from app.api.auditor_workspace import router as auditor_workspace_router
app.include_router(auditor_workspace_router)
