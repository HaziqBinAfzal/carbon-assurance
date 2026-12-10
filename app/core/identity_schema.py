from app.core.database import connect


def initialize():
    with connect() as connection:
        with connection.cursor() as cursor:

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (
                        role IN (
                            'sustainability',
                            'verifier',
                            'auditor'
                        )
                    ),
                    active BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMPTZ NOT NULL
                        DEFAULT NOW()
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL
                        REFERENCES users(id) ON DELETE CASCADE,
                    created_at TIMESTAMPTZ NOT NULL
                        DEFAULT NOW(),
                    expires_at TIMESTAMPTZ NOT NULL
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS period_access (
                    user_id TEXT NOT NULL REFERENCES users(id),
                    period_id TEXT NOT NULL
                        REFERENCES reporting_periods(id),
                    PRIMARY KEY (user_id, period_id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS audit_events (
                    id BIGSERIAL PRIMARY KEY,
                    actor_id TEXT,
                    event_type TEXT NOT NULL,
                    resource TEXT,
                    outcome TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL
                        DEFAULT NOW()
                )
            """)

    print("Identity schema initialized")


if __name__ == "__main__":
    initialize()
