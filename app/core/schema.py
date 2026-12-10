from app.core.database import connect

SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS companies (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        industry TEXT NOT NULL,
        simulated BOOLEAN NOT NULL DEFAULT TRUE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS reporting_periods (
        id TEXT PRIMARY KEY,
        company_id TEXT NOT NULL REFERENCES companies(id),
        start_date DATE NOT NULL,
        end_date DATE NOT NULL,
        status TEXT NOT NULL DEFAULT 'collecting',
        CHECK (end_date >= start_date),
        CHECK (status IN (
            'collecting', 'review', 'audit', 'released'
        ))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS emission_factors (
        id TEXT PRIMARY KEY,
        version TEXT NOT NULL,
        activity_type TEXT NOT NULL,
        unit TEXT NOT NULL,
        scope INTEGER NOT NULL CHECK (scope BETWEEN 1 AND 3),
        kg_co2e_per_unit NUMERIC(18,8) NOT NULL
            CHECK (kg_co2e_per_unit >= 0),
        source TEXT NOT NULL,
        simulated BOOLEAN NOT NULL DEFAULT TRUE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS activity_records (
        id TEXT PRIMARY KEY,
        period_id TEXT NOT NULL REFERENCES reporting_periods(id),
        factor_id TEXT NOT NULL REFERENCES emission_factors(id),
        meter_id TEXT NOT NULL,
        quantity NUMERIC(18,4) NOT NULL CHECK (quantity >= 0),
        source TEXT NOT NULL,
        simulated BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS esg_claims (
        id TEXT PRIMARY KEY,
        period_id TEXT NOT NULL REFERENCES reporting_periods(id),
        baseline_period_id TEXT NOT NULL
            REFERENCES reporting_periods(id),
        claim_text TEXT NOT NULL,
        scope INTEGER NOT NULL CHECK (scope BETWEEN 1 AND 3),
        claimed_change_pct NUMERIC(8,2) NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending'
    )
    """
]


def initialize():
    with connect() as connection:
        with connection.cursor() as cursor:
            for statement in SCHEMA:
                cursor.execute(statement)

    print("Database schema initialized")


if __name__ == "__main__":
    initialize()
