from app.core.database import connect


def initialize():

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                CREATE TABLE IF NOT EXISTS regulatory_observations (
                    id BIGSERIAL PRIMARY KEY,
                    source_id TEXT NOT NULL,
                    content_sha256 TEXT,
                    status TEXT NOT NULL,
                    detail TEXT,
                    checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS regulatory_source_idx
                ON regulatory_observations(source_id, id DESC)
            """)


if __name__ == "__main__":
    initialize()
    print("PASS: Regulatory monitoring schema initialized")
