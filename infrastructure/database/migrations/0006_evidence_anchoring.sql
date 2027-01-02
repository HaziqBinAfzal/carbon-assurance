CREATE TABLE assurance.evidence_anchor_jobs (
    evidence_id UUID PRIMARY KEY
        REFERENCES assurance.evidence(id),

    status VARCHAR(30) NOT NULL DEFAULT 'pending'
        CHECK (
            status IN (
                'pending',
                'processing',
                'anchored',
                'retry_required',
                'integrity_failed'
            )
        ),

    attempts INTEGER NOT NULL DEFAULT 0,

    transaction_id TEXT,

    last_error TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX evidence_anchor_jobs_pending_idx
ON assurance.evidence_anchor_jobs (
    status,
    next_attempt_at
);

CREATE FUNCTION assurance.queue_evidence_anchor()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO assurance.evidence_anchor_jobs (
        evidence_id
    )
    VALUES (NEW.id)
    ON CONFLICT DO NOTHING;

    RETURN NEW;
END;
$$;

CREATE TRIGGER evidence_anchor_queue_trigger
AFTER INSERT ON assurance.evidence
FOR EACH ROW
EXECUTE FUNCTION assurance.queue_evidence_anchor();

INSERT INTO assurance.evidence_anchor_jobs (
    evidence_id
)
SELECT id
FROM assurance.evidence
ON CONFLICT DO NOTHING;

GRANT SELECT, INSERT
ON assurance.evidence_anchor_jobs
TO carbon_app;
