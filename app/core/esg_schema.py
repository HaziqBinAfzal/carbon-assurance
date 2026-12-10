from app.core.database import connect


def initialize():

    with connect() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS esg_ml_assessments (
                id TEXT PRIMARY KEY,
                claim_id TEXT NOT NULL
                    REFERENCES esg_claims(id),
                period_id TEXT NOT NULL
                    REFERENCES reporting_periods(id),
                model_id TEXT NOT NULL
                    REFERENCES ml_models(id),
                evidence_hash TEXT NOT NULL,
                evidence JSONB NOT NULL,
                result JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL
                    DEFAULT NOW()
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS esg_ml_period_idx
            ON esg_ml_assessments(period_id, created_at DESC)
        """)

    print("ESG assessment schema initialized")


if __name__ == "__main__":
    initialize()
