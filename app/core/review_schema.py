from app.core.database import connect


def initialize():
    with connect() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS review_notes (
                id BIGSERIAL PRIMARY KEY,
                finding_id TEXT NOT NULL REFERENCES findings(id),
                actor_id TEXT NOT NULL,
                actor_role TEXT NOT NULL,
                note TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                CHECK (char_length(note) BETWEEN 10 AND 2000)
            )
        """)

    print("Review notes schema initialized")


if __name__ == "__main__":
    initialize()
