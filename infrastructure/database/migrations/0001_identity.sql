CREATE TABLE assurance.organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(200) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE assurance.users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID
        REFERENCES assurance.organizations(id),
    email VARCHAR(254) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    role VARCHAR(30) NOT NULL
        CHECK (
            role IN (
                'administrator',
                'operator',
                'auditor'
            )
        ),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (email = lower(email)),
    CHECK (
        role <> 'operator'
        OR organization_id IS NOT NULL
    )
);

CREATE TABLE assurance.sessions (
    token_hash CHAR(64) PRIMARY KEY,
    user_id UUID NOT NULL
        REFERENCES assurance.users(id)
        ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    CHECK (expires_at > created_at)
);

CREATE TABLE assurance.security_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id UUID REFERENCES assurance.users(id),
    event_type VARCHAR(100) NOT NULL,
    outcome VARCHAR(20) NOT NULL
        CHECK (outcome IN ('success', 'failure', 'denied')),
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX sessions_user_id_idx
    ON assurance.sessions(user_id);

CREATE INDEX sessions_expiry_idx
    ON assurance.sessions(expires_at);

CREATE INDEX security_events_time_idx
    ON assurance.security_events(occurred_at);

GRANT SELECT, INSERT, UPDATE
    ON assurance.organizations
    TO carbon_app;

GRANT SELECT, INSERT, UPDATE
    ON assurance.users
    TO carbon_app;

GRANT SELECT, INSERT, UPDATE, DELETE
    ON assurance.sessions
    TO carbon_app;

GRANT INSERT
    ON assurance.security_events
    TO carbon_app;
