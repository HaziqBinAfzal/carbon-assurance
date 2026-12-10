from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row

from app.core.database import connect
from app.core.security import current_user
from app.core.authorization import (
    allowed_periods,
    require_period,
)

router = APIRouter(
    prefix="/api",
    tags=["Reporting data"],
)


def query(statement, params=()):
    with connect() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(statement, params)
            return cursor.fetchall()


@router.get("/companies")
def companies(user=Depends(current_user)):
    allowed = allowed_periods(user)

    if allowed is None:
        return query("SELECT * FROM companies ORDER BY id")

    return query("""
        SELECT DISTINCT c.*
        FROM companies c
        JOIN reporting_periods p ON p.company_id = c.id
        WHERE p.id = ANY(%s)
        ORDER BY c.id
    """, (list(allowed),))


@router.get("/periods")
def periods(user=Depends(current_user)):
    allowed = allowed_periods(user)

    if allowed is None:
        return query("""
            SELECT * FROM reporting_periods
            ORDER BY start_date
        """)

    return query("""
        SELECT * FROM reporting_periods
        WHERE id = ANY(%s)
        ORDER BY start_date
    """, (list(allowed),))


@router.get("/factors")
def factors(user=Depends(current_user)):
    allowed = allowed_periods(user)

    if allowed is None:
        return query("""
            SELECT * FROM emission_factors
            ORDER BY scope, version
        """)

    return query("""
        SELECT DISTINCT f.*
        FROM emission_factors f
        JOIN activity_records a ON a.factor_id = f.id
        WHERE a.period_id = ANY(%s)
        ORDER BY f.scope, f.version
    """, (list(allowed),))


@router.get("/periods/{period_id}/evidence")
def evidence(period_id: str, user=Depends(current_user)):
    require_period(period_id, user)

    periods = query(
        "SELECT * FROM reporting_periods WHERE id = %s",
        (period_id,)
    )

    if not periods:
        raise HTTPException(404, "Reporting period not found")

    readings = query("""
        SELECT
            a.*,
            f.scope,
            f.activity_type,
            f.unit,
            f.version AS factor_version,
            f.kg_co2e_per_unit,
            f.source AS factor_source
        FROM activity_records a
        JOIN emission_factors f ON f.id = a.factor_id
        WHERE a.period_id = %s
        ORDER BY f.scope, a.id
    """, (period_id,))

    claims = query("""
        SELECT * FROM esg_claims
        WHERE period_id = %s
        ORDER BY id
    """, (period_id,))

    allowed = allowed_periods(user)

    for claim in claims:
        claim["baseline_accessible"] = (
            allowed is None
            or claim["baseline_period_id"] in allowed
        )

    return {
        "period": periods[0],
        "activity_records": readings,
        "claims": claims,
    }
