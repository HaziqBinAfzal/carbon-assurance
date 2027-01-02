"""Authenticated emissions retrieval and aggregation."""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.authorization import require_roles
from app.services.emissions.storage import query_measurements

router = APIRouter(
    prefix="/api/emissions",
    tags=["Emissions"],
    dependencies=[Depends(require_roles("administrator"))],
)


def retrieve(hours, limit):
    try:
        return query_measurements(hours, limit)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Emissions storage unavailable",
        ) from exc


@router.get("/measurements")
def measurements(
    hours: int = Query(24, ge=1, le=8760),
    limit: int = Query(100, ge=1, le=1000),
):
    return {
        "hours": hours,
        "measurements": retrieve(hours, limit),
    }


@router.get("/summary")
def summary(hours: int = Query(24, ge=1, le=8760)):
    rows = retrieve(hours, 10000)

    if len(rows) >= 10000:
        raise HTTPException(
            status_code=422,
            detail="Reporting window too large; reduce hours",
        )

    totals = {"1": Decimal("0"), "2": Decimal("0")}

    for row in rows:
        totals[row["scope"]] += Decimal(row["kg_co2e"])

    return {
        "hours": hours,
        "measurement_count": len(rows),
        "scope_1_kg_co2e": str(totals["1"]),
        "scope_2_kg_co2e": str(totals["2"]),
        "total_kg_co2e": str(sum(totals.values())),
        "demonstration_only": True,
    }
