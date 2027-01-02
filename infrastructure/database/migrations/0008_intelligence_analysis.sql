CREATE TABLE assurance.intelligence_analyses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    evidence_id UUID NOT NULL
        REFERENCES assurance.evidence(id),

    evidence_sha256 CHAR(64) NOT NULL,

    analysis_type VARCHAR(50) NOT NULL
        CHECK (
            analysis_type IN (
                'esg_claim_verification',
                'scope3_estimation',
                'anomaly_detection',
                'peer_benchmark',
                'unified_esg_analysis'
            )
        ),

    inputs JSONB NOT NULL,
    results JSONB NOT NULL,

    analysis_sha256 CHAR(64) NOT NULL,

    created_by UUID NOT NULL
        REFERENCES assurance.users(id),

    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX intelligence_analyses_evidence_idx
ON assurance.intelligence_analyses(evidence_id);

CREATE INDEX intelligence_analyses_created_idx
ON assurance.intelligence_analyses(created_at DESC);

GRANT SELECT, INSERT
ON assurance.intelligence_analyses
TO carbon_app;
