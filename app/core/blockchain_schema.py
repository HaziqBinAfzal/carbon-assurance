from app.core.database import connect


def initialize():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS
                blockchain_transaction_requests (
                    request_id UUID PRIMARY KEY,
                    actor_id TEXT NOT NULL,
                    actor_role TEXT NOT NULL,
                    registry TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    payload_hash TEXT NOT NULL,
                    payload JSONB NOT NULL,
                    status TEXT NOT NULL CHECK (
                        status IN (
                            'PENDING',
                            'COMMITTED',
                            'NOT_SUBMITTED',
                            'INVALID',
                            'UNKNOWN'
                        )
                    ),
                    transaction_id TEXT,
                    response JSONB,
                    created_at TIMESTAMPTZ NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,
                    completed_at TIMESTAMPTZ
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS
                blockchain_transaction_actor_idx
                ON blockchain_transaction_requests (
                    actor_id,
                    created_at DESC
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS
                blockchain_transaction_txid_idx
                ON blockchain_transaction_requests (
                    transaction_id
                )
            """)


if __name__ == "__main__":
    initialize()
    print("Blockchain transaction audit schema ready")
