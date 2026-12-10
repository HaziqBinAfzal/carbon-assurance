from app.core.database import connect


def initialize():
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS findings (
                    id TEXT PRIMARY KEY,
                    period_id TEXT NOT NULL
                        REFERENCES reporting_periods(id),
                    claim_id TEXT NOT NULL
                        REFERENCES esg_claims(id),
                    category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    details JSONB NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL
                        DEFAULT NOW(),
                    CHECK (
                        severity IN ('low', 'medium', 'high')
                    ),
                    CHECK (
                        status IN ('open', 'resolved')
                    )
                )
            """)

    print("Findings schema initialized")


if __name__ == "__main__":
    initialize()
