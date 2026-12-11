"""Persistent, single-use intelligence confirmations."""

from app.core.database import connect


def initialize():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS
                    intelligence_confirmations (
                    id UUID PRIMARY KEY,

                    token_sha256 TEXT NOT NULL UNIQUE
                        CHECK (
                            token_sha256 ~ '^[a-f0-9]{64}$'
                        ),

                    owner_id TEXT NOT NULL
                        REFERENCES users(id),

                    session_id UUID NOT NULL
                        REFERENCES intelligence_sessions(id),

                    intent TEXT NOT NULL,

                    workflow TEXT NOT NULL,

                    instruction TEXT NOT NULL
                        CHECK (
                            char_length(instruction)
                                BETWEEN 1 AND 4000
                        ),

                    filename TEXT NOT NULL
                        CHECK (
                            char_length(filename)
                                BETWEEN 1 AND 255
                        ),

                    evidence_sha256 TEXT NOT NULL
                        CHECK (
                            evidence_sha256 ~ '^[a-f0-9]{64}$'
                        ),

                    evidence_size INTEGER NOT NULL
                        CHECK (
                            evidence_size
                                BETWEEN 1 AND 1048576
                        ),

                    media_type TEXT NOT NULL
                        CHECK (media_type = 'text/csv'),

                    created_at TIMESTAMPTZ NOT NULL
                        DEFAULT clock_timestamp(),

                    expires_at TIMESTAMPTZ NOT NULL,

                    consumed_at TIMESTAMPTZ,

                    run_id UUID UNIQUE
                        REFERENCES intelligence_runs(id),

                    CHECK (expires_at > created_at),

                    CHECK (
                        expires_at <=
                            created_at + INTERVAL '120 seconds'
                    ),

                    CHECK (
                        (consumed_at IS NULL AND run_id IS NULL)
                        OR
                        (consumed_at IS NOT NULL
                            AND run_id IS NOT NULL)
                    ),

                    CHECK (
                        consumed_at IS NULL
                        OR (
                            consumed_at >= created_at
                            AND consumed_at < expires_at
                        )
                    )
                )
            """)

            cur.execute("""
                ALTER TABLE intelligence_confirmations
                ADD COLUMN IF NOT EXISTS
                    login_session_sha256 TEXT
                    CHECK (
                        login_session_sha256
                            ~ '^[a-f0-9]{64}$'
                    )
            """)

            cur.execute("""
                ALTER TABLE intelligence_confirmations
                DROP CONSTRAINT IF EXISTS
                    intelligence_confirmations_intent_check,
                DROP CONSTRAINT IF EXISTS
                    intelligence_confirmations_workflow_check
            """)

            cur.execute("""
                ALTER TABLE intelligence_confirmations
        DROP CONSTRAINT IF EXISTS
        intelligence_confirmations_workflow_pair,
        DROP CONSTRAINT IF EXISTS
        intelligence_confirmations_workflow_pair_v2,
        DROP CONSTRAINT IF EXISTS
            intelligence_confirmations_workflow_pair_v3,
        DROP CONSTRAINT IF EXISTS
            intelligence_confirmations_workflow_pair_v4,
        DROP CONSTRAINT IF EXISTS
            intelligence_confirmations_workflow_pair_v5;

    DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM pg_constraint
                        WHERE conrelid =
                            'intelligence_confirmations'::regclass
                        AND conname =
                            'intelligence_confirmations_workflow_pair_v6'
                    ) THEN
                        ALTER TABLE intelligence_confirmations
                        ADD CONSTRAINT
                            intelligence_confirmations_workflow_pair_v6
                        CHECK (
                            (
                                intent = 'verify_scope1_emissions'
                                AND workflow =
                                    'scope1_natural_gas_verification'
                            )
                            OR
                            (
                                intent = 'verify_scope2_electricity'
                                AND workflow =
                                    'scope2_electricity_verification'
                            )
                    OR (
                        intent = 'estimate_scope3_emissions'
                        AND workflow = 'scope3_freight_estimation'
                    )
                    OR (
                        intent = 'inspect_carbon_credits'
                        AND workflow = 'carbon_credit_inspection'
                    )
                    OR (
                        intent = 'review_evidence'
                        AND workflow = 'evidence_assurance_review'
                    )
                    OR (
                        intent = 'analyze_sustainability_claim'
                        AND workflow = 'greenwashing_claim_analysis'
                    )
                    OR (
                        intent = 'review_regulatory_requirements'
                        AND workflow = 'regulatory_readiness_review'
                    )
                    OR (
                        intent = 'inspect_software_quality'
                        AND workflow = 'software_quality_review'
                    )
                        );
                    END IF;
                END
                $$;
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS
                    intelligence_confirmations_owner_idx
                ON intelligence_confirmations(
                    owner_id,
                    session_id,
                    created_at DESC
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS
                    intelligence_confirmations_expiry_idx
                ON intelligence_confirmations(expires_at)
                WHERE consumed_at IS NULL
            """)

    print("Confirmation schema initialized")


if __name__ == "__main__":
    initialize()
