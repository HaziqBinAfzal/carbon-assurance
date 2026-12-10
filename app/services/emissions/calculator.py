from decimal import Decimal

from psycopg.rows import dict_row

from app.core.database import connect


def calculate_tonnes(quantity, factor):
    quantity = Decimal(str(quantity))
    factor = Decimal(str(factor))

    if not quantity.is_finite() or not factor.is_finite():
        raise ValueError("Inputs must be finite")

    if quantity < 0 or factor < 0:
        raise ValueError("Negative inputs are not permitted")

    return quantity * factor / Decimal("1000")


def percentage_change(baseline, current):
    baseline = Decimal(str(baseline))
    current = Decimal(str(current))

    if not baseline.is_finite() or not current.is_finite():
        raise ValueError("Inputs must be finite")

    if baseline <= 0 or current < 0:
        raise ValueError("Invalid comparison values")

    return (current - baseline) / baseline * 100


def inventory(period_id, cursor):
    cursor.execute("""
        SELECT * FROM reporting_periods WHERE id = %s
    """, (period_id,))

    period = cursor.fetchone()

    if period is None:
        raise LookupError("Reporting period not found")

    cursor.execute("""
        SELECT
            a.id,
            a.meter_id,
            a.quantity,
            a.source,
            a.simulated,
            f.id AS factor_id,
            f.scope,
            f.unit,
            f.version,
            f.kg_co2e_per_unit,
            f.source AS factor_source
        FROM activity_records a
        JOIN emission_factors f ON f.id = a.factor_id
        WHERE a.period_id = %s
        ORDER BY a.id
    """, (period_id,))

    rows = cursor.fetchall()

    totals = {1: None, 2: None, 3: None}
    calculations = []

    for row in rows:
        tonnes = calculate_tonnes(
            row["quantity"],
            row["kg_co2e_per_unit"]
        )

        scope = row["scope"]

        if totals[scope] is None:
            totals[scope] = Decimal("0")

        totals[scope] += tonnes

        calculations.append({
            **row,
            "emissions_tco2e": tonnes,
            "formula": "quantity * factor / 1000",
        })

    known = [v for v in totals.values() if v is not None]

    return {
        "period": period,
        "scope1_tco2e": totals[1],
        "scope2_tco2e": totals[2],
        "scope3_tco2e": totals[3],
        "known_total_tco2e": sum(known, Decimal("0"))
            if known else None,
        "all_three_scopes_have_records":
            all(v is not None for v in totals.values()),
        "missing_scopes": [
            s for s, v in totals.items() if v is None
        ],
        "calculations": calculations,
        "assurance_status": "not_independently_verified",
    }


def get_inventory(period_id):
    with connect() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            return inventory(period_id, cursor)
