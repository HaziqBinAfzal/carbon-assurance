CREATE TABLE assurance.evidence (
    id UUID PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    source VARCHAR(100) NOT NULL,
    media_type VARCHAR(100) NOT NULL,
    content BYTEA NOT NULL,
    sha256 CHAR(64) NOT NULL,
    collected_by UUID NOT NULL REFERENCES assurance.users(id),
    collected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (octet_length(content) BETWEEN 1 AND 5242880)
);

CREATE TABLE assurance.evidence_access (
    evidence_id UUID NOT NULL REFERENCES assurance.evidence(id),
    auditor_id UUID NOT NULL REFERENCES assurance.users(id),
    granted_by UUID NOT NULL REFERENCES assurance.users(id),
    granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at TIMESTAMPTZ,
    PRIMARY KEY (evidence_id, auditor_id)
);

CREATE TABLE assurance.evidence_events (
    id UUID PRIMARY KEY,
    evidence_id UUID NOT NULL REFERENCES assurance.evidence(id),
    actor_id UUID NOT NULL REFERENCES assurance.users(id),
    event_type VARCHAR(50) NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX evidence_access_auditor_idx
    ON assurance.evidence_access(auditor_id);

CREATE INDEX evidence_events_evidence_idx
    ON assurance.evidence_events(evidence_id, occurred_at);

GRANT SELECT, INSERT ON assurance.evidence TO carbon_app;
GRANT SELECT, INSERT, UPDATE ON assurance.evidence_access TO carbon_app;
GRANT SELECT, INSERT ON assurance.evidence_events TO carbon_app;
