from app.core.database import connect


def initialize():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS regulatory_submissions (
                    id TEXT PRIMARY KEY,
                    report_id TEXT NOT NULL
                        REFERENCES disclosure_reports(id),
                    period_id TEXT NOT NULL
                        REFERENCES reporting_periods(id),
                    report_sha256 TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN (
                        'PREPARED',
                        'APPROVED',
                        'SIMULATED_SUBMITTED',
                        'SIMULATED_ACKNOWLEDGED',
                        'SIMULATED_REJECTED',
                        'CANCELLED'
                    )),
                    prepared_by TEXT NOT NULL,
                    approved_by TEXT,
                    receipt_id TEXT UNIQUE,
                    simulated BOOLEAN NOT NULL DEFAULT TRUE
                        CHECK (simulated = TRUE),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE(report_id, destination)
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS regulatory_submission_events (
                    id BIGSERIAL PRIMARY KEY,
                    submission_id TEXT NOT NULL
                        REFERENCES regulatory_submissions(id),
                    previous_status TEXT,
                    new_status TEXT NOT NULL,
                    action TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    actor_role TEXT NOT NULL,
                    event_sha256 TEXT NOT NULL,
                    previous_event_sha256 TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS submission_period_idx
                ON regulatory_submissions(period_id)
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS submission_events_idx
                ON regulatory_submission_events(submission_id, id)
            """)


if __name__ == "__main__":
    initialize()
    print("PASS: Regulatory submission storage initialized")
