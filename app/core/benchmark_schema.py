from app.core.database import connect


def initialize():

    with connect() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS production_records (
                period_id TEXT PRIMARY KEY
                    REFERENCES reporting_periods(id),
                output_tonnes NUMERIC(18,4) NOT NULL
                    CHECK (output_tonnes > 0),
                source TEXT NOT NULL,
                simulated BOOLEAN NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS industry_peers (
                id TEXT PRIMARY KEY,
                dataset_version TEXT NOT NULL,
                industry TEXT NOT NULL,
                reporting_period TEXT NOT NULL,
                production_tonnes NUMERIC(18,4) NOT NULL
                    CHECK (production_tonnes > 0),
                scope1_tco2e NUMERIC(18,4) NOT NULL
                    CHECK (scope1_tco2e >= 0),
                scope2_tco2e NUMERIC(18,4) NOT NULL
                    CHECK (scope2_tco2e >= 0),
                methodology TEXT NOT NULL,
                simulated BOOLEAN NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS benchmark_assessments (
                id TEXT PRIMARY KEY,
                period_id TEXT NOT NULL
                    REFERENCES reporting_periods(id),
                dataset_version TEXT NOT NULL,
                evidence_hash TEXT NOT NULL,
                result JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)

    print("Benchmarking schema initialized")


if __name__ == "__main__":
    initialize()
