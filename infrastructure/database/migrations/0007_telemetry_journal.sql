CREATE TABLE assurance.telemetry_ingestion (
    event_id CHAR(64) PRIMARY KEY,
    payload_sha256 CHAR(64) NOT NULL,
    measurement JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'stored')),
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    stored_at TIMESTAMPTZ
);

CREATE TABLE assurance.telemetry_conflicts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id CHAR(64) NOT NULL
        REFERENCES assurance.telemetry_ingestion(event_id),
    original_sha256 CHAR(64) NOT NULL,
    conflicting_sha256 CHAR(64) NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(event_id, conflicting_sha256)
);

GRANT SELECT ON assurance.telemetry_ingestion
TO carbon_app;

GRANT SELECT ON assurance.telemetry_conflicts
TO carbon_app;
