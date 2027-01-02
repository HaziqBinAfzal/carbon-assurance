CREATE TABLE assurance.automation_jobs (
    id VARCHAR(64) PRIMARY KEY,
    job_type VARCHAR(40) NOT NULL
        CHECK (job_type IN (
            'regulatory_monitoring',
            'emissions_collection'
        )),
    interval_seconds INTEGER NOT NULL
        CHECK (interval_seconds >= 300),
    enabled BOOLEAN NOT NULL DEFAULT true,
    next_run_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_run_at TIMESTAMPTZ
);

CREATE TABLE assurance.automation_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id VARCHAR(64) NOT NULL
        REFERENCES assurance.automation_jobs(id),
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'running',
            'completed',
            'failed',
            'interrupted'
        )),
    result JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX automation_runs_job_idx
ON assurance.automation_runs(job_id, started_at DESC);

INSERT INTO assurance.automation_jobs
    (id, job_type, interval_seconds)
VALUES
    ('regulatory-monitoring', 'regulatory_monitoring', 86400),
    ('emissions-collection', 'emissions_collection', 3600);

GRANT SELECT ON assurance.automation_jobs
TO carbon_app;

GRANT SELECT ON assurance.automation_runs
TO carbon_app;
