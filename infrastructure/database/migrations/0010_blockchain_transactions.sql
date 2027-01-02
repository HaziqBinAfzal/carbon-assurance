CREATE TABLE assurance.blockchain_identities (
    user_id UUID PRIMARY KEY
        REFERENCES assurance.users(id),
    signer_alias VARCHAR(64) NOT NULL UNIQUE,
    fabric_identity TEXT NOT NULL UNIQUE,
    msp_id VARCHAR(32) NOT NULL
        CHECK (msp_id IN ('Org1MSP', 'Org2MSP')),
    signing_role VARCHAR(20) NOT NULL
        CHECK (signing_role IN (
            'operator', 'verifier', 'registry'
        )),
    enabled BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CHECK (
        (signing_role = 'operator' AND msp_id = 'Org1MSP')
        OR
        (signing_role IN ('verifier', 'registry')
         AND msp_id = 'Org2MSP')
    )
);

CREATE TABLE assurance.blockchain_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    requested_by UUID NOT NULL
        REFERENCES assurance.users(id),
    signer_alias VARCHAR(64) NOT NULL,
    operation VARCHAR(32) NOT NULL
        CHECK (operation IN (
            'issue',
            'transfer',
            'retire',
            'verification',
            'registry'
        )),
    arguments JSONB NOT NULL,
    request_sha256 CHAR(64) NOT NULL,
    idempotency_key UUID NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (status IN (
            'pending',
            'processing',
            'committed',
            'rejected',
            'review_required'
        )),
    transaction_id TEXT,
    receipt JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,

    UNIQUE (requested_by, idempotency_key)
);

CREATE INDEX blockchain_requests_status_idx
ON assurance.blockchain_requests(status, created_at);

CREATE TABLE assurance.blockchain_request_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID NOT NULL
        REFERENCES assurance.blockchain_requests(id),
    event_type VARCHAR(40) NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

GRANT SELECT ON assurance.blockchain_identities
TO carbon_app;

GRANT SELECT ON assurance.blockchain_requests
TO carbon_app;

GRANT INSERT (
    id,
    requested_by,
    signer_alias,
    operation,
    arguments,
    request_sha256,
    idempotency_key
)
ON assurance.blockchain_requests
TO carbon_app;

GRANT SELECT, INSERT
ON assurance.blockchain_request_events
TO carbon_app;
