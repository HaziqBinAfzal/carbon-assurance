"""Persistent intelligence sessions and evidence."""

from app.core.database import connect


def initialize():
    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                CREATE TABLE IF NOT EXISTS intelligence_sessions (
                    id UUID PRIMARY KEY,
                    owner_id TEXT NOT NULL
                        REFERENCES users(id),
                    title TEXT NOT NULL
                        CHECK (char_length(title) BETWEEN 1 AND 200),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS intelligence_messages (
                    id UUID PRIMARY KEY,
                    session_id UUID NOT NULL
                        REFERENCES intelligence_sessions(id),
                    role TEXT NOT NULL
                        CHECK (role IN ('user', 'assistant')),
                    content TEXT NOT NULL
                        CHECK (char_length(content) BETWEEN 1 AND 32000),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS intelligence_evidence (
                    id UUID PRIMARY KEY,
                    session_id UUID NOT NULL
                        REFERENCES intelligence_sessions(id),
                    filename TEXT NOT NULL
                        CHECK (char_length(filename) BETWEEN 1 AND 255),
                    media_type TEXT NOT NULL
                        CHECK (media_type = 'text/csv'),
                    content BYTEA NOT NULL,
                    content_sha256 TEXT NOT NULL
                        CHECK (content_sha256 ~ '^[a-f0-9]{64}$'),
                    size_bytes INTEGER NOT NULL
                        CHECK (size_bytes BETWEEN 1 AND 1048576),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    CHECK (octet_length(content) = size_bytes),
                    UNIQUE (session_id, content_sha256),
                    UNIQUE (session_id, id)
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS intelligence_runs (
                    id UUID PRIMARY KEY,
                    session_id UUID NOT NULL
                        REFERENCES intelligence_sessions(id),
                    evidence_id UUID NOT NULL,
                    workflow TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (
                        status IN (
                            'queued',
                            'running',
                            'completed',
                            'failed',
                            'cancelled'
                        )
                    ),
                    result JSONB,
                    error_code TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    started_at TIMESTAMPTZ,
                    completed_at TIMESTAMPTZ,
                    FOREIGN KEY (session_id, evidence_id)
                        REFERENCES intelligence_evidence(session_id, id)
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS intelligence_events (
                    id BIGSERIAL PRIMARY KEY,
                    run_id UUID NOT NULL
                        REFERENCES intelligence_runs(id),
                    sequence INTEGER NOT NULL CHECK (sequence > 0),
                    stage TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (
                        status IN (
                            'running',
                            'completed',
                            'passed',
                            'flagged',
                            'pending',
                            'failed',
                            'cancelled'
                        )
                    ),
                    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                    duration_ms DOUBLE PRECISION
                        CHECK (duration_ms >= 0),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (run_id, sequence)
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS
                    intelligence_sessions_owner_idx
                ON intelligence_sessions(owner_id, updated_at DESC)
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS
                    intelligence_messages_session_idx
                ON intelligence_messages(session_id, created_at)
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS
                    intelligence_runs_session_idx
                ON intelligence_runs(session_id, created_at DESC)
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS intelligence_analyses (
                    run_id UUID PRIMARY KEY
                        REFERENCES intelligence_runs(id)
                        ON DELETE CASCADE,
                    pipeline_version TEXT NOT NULL,
                    verification_result_sha256 TEXT NOT NULL
                        CHECK (
                            verification_result_sha256
                            ~ '^[0-9a-f]{64}$'
                        ),
                    analysis JSONB NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

    print("Intelligence schema initialized")


if __name__ == "__main__":
    initialize()
