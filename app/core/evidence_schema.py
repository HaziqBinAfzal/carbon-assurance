from app.core.database import connect


def initialize():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS evidence_snapshots (
                    id TEXT PRIMARY KEY,
                    period_id TEXT NOT NULL
                        REFERENCES reporting_periods(id),
                    collected_by TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    evidence JSONB NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE(period_id, content_sha256)
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS
                evidence_snapshots_period_idx
                ON evidence_snapshots(period_id, created_at DESC)
            """)


if __name__ == "__main__":
    initialize()
    print("PASS: Audit evidence schema initialized")
