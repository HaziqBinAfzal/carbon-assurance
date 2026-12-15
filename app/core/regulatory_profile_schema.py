from app.core.database import connect

SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS regulatory_profiles (
        period_id TEXT PRIMARY KEY
            REFERENCES reporting_periods(id),

        jurisdiction TEXT NOT NULL,

        entity_category TEXT NOT NULL
            CHECK (entity_category IN (
                'EU_UNDERTAKING',
                'NON_EU',
                'UNKNOWN'
            )),

        financial_year_start INTEGER NOT NULL
            CHECK (financial_year_start BETWEEN 1900 AND 2100),

        average_employees INTEGER
            CHECK (average_employees >= 0),

        net_turnover_eur NUMERIC(24,2)
            CHECK (net_turnover_eur >= 0),

        sec_registrant BOOLEAN,

        evidence_reference TEXT NOT NULL
            CHECK (length(trim(evidence_reference)) > 0),

        simulated BOOLEAN NOT NULL DEFAULT TRUE,

        updated_by TEXT NOT NULL,

        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """
]


def initialize():
    with connect() as connection:
        with connection.cursor() as cursor:
            for statement in SCHEMA:
                cursor.execute(statement)


if __name__ == "__main__":
    initialize()
    print("Regulatory profile schema initialized")
