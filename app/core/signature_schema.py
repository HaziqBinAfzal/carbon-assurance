from app.core.database import connect


def initialize():

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                CREATE TABLE IF NOT EXISTS evidence_signatures (
                    snapshot_id TEXT PRIMARY KEY
                        REFERENCES evidence_snapshots(id),
                    algorithm TEXT NOT NULL
                        CHECK (algorithm = 'Ed25519'),
                    key_id TEXT NOT NULL,
                    signature TEXT NOT NULL,
                    signed_by TEXT NOT NULL,
                    signed_at TIMESTAMPTZ NOT NULL
                )
            """)


if __name__ == "__main__":
    initialize()
    print("PASS: Signature schema initialized")
