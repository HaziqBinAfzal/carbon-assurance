from app.core.database import connect


def initialize():

    with connect() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS sustainability_reports (
                id TEXT PRIMARY KEY,
                period_id TEXT NOT NULL
                    REFERENCES reporting_periods(id),
                baseline_period_id TEXT NOT NULL
                    REFERENCES reporting_periods(id),
                title TEXT NOT NULL,
                report_text TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                submitted_by TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS nlp_assessments (
                id TEXT PRIMARY KEY,
                report_id TEXT NOT NULL
                    REFERENCES sustainability_reports(id),
                engine_id TEXT NOT NULL,
                evidence_hash TEXT NOT NULL,
                result JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)

    print("NLP schema initialized")


if __name__ == "__main__":
    initialize()
