from app.core.database import connect


def initialize():

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                CREATE TABLE IF NOT EXISTS disclosure_reports (
                    id TEXT PRIMARY KEY,
                    period_id TEXT NOT NULL
                        REFERENCES reporting_periods(id),
                    snapshot_id TEXT NOT NULL
                        REFERENCES evidence_snapshots(id),
                    report_sha256 TEXT NOT NULL,
                    report JSONB NOT NULL,
                    key_id TEXT NOT NULL,
                    signature TEXT NOT NULL,
                    generated_by TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL,
                    UNIQUE(period_id, report_sha256)
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS disclosure_period_idx
                ON disclosure_reports(period_id, created_at DESC)
            """)


if __name__ == "__main__":
    initialize()
    print("PASS: Disclosure storage initialized")
