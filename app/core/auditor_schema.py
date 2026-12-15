from app.core.database import connect


def initialize():
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS auditor_decisions (
                id BIGSERIAL PRIMARY KEY,
                snapshot_id TEXT NOT NULL
                    REFERENCES evidence_snapshots(id),
                period_id TEXT NOT NULL
                    REFERENCES reporting_periods(id),
                reviewer_id TEXT NOT NULL
                    REFERENCES users(id),
                evidence_sha256 TEXT NOT NULL
                    CHECK (evidence_sha256 ~ '^[a-f0-9]{64}$'),
                decision TEXT NOT NULL CHECK (
                    decision IN (
                        'REVIEWED',
                        'CORRECTIONS_REQUIRED',
                        'INSUFFICIENT_EVIDENCE'
                    )
                ),
                rationale TEXT NOT NULL CHECK (
                    char_length(rationale) BETWEEN 20 AND 4000
                ),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        conn.execute("""
            ALTER TABLE auditor_decisions
            ADD COLUMN IF NOT EXISTS review_kind TEXT
            NOT NULL DEFAULT 'EXTERNAL_AUDITOR'
            CHECK (
                review_kind IN (
                    'EXTERNAL_AUDITOR',
                    'INTERNAL_REVIEW'
                )
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS auditor_decisions_snapshot_idx
            ON auditor_decisions(snapshot_id, id DESC)
        """)


    with connect() as conn:
        conn.execute("""
            CREATE OR REPLACE FUNCTION
                reject_auditor_decision_mutation()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION
                    'Recorded auditor decisions are append-only';
            END;
            $$
        """)

        conn.execute("""
            CREATE OR REPLACE TRIGGER
                auditor_decisions_append_only
            BEFORE UPDATE OR DELETE
            ON auditor_decisions
            FOR EACH ROW
            EXECUTE FUNCTION
                reject_auditor_decision_mutation()
        """)

        conn.execute("""
            CREATE OR REPLACE TRIGGER
                auditor_decisions_no_truncate
            BEFORE TRUNCATE
            ON auditor_decisions
            FOR EACH STATEMENT
            EXECUTE FUNCTION
                reject_auditor_decision_mutation()
        """)

    print("Auditor decision schema initialized")


if __name__ == "__main__":
    initialize()
