UPDATE assurance.regulatory_sources
SET source_url =
'https://www.sec.gov/files/rules/final/2024/33-11275.pdf'
WHERE id = 'SEC';

CREATE TABLE assurance.regulatory_checks (
    id UUID PRIMARY KEY,
    source_id VARCHAR(50) NOT NULL
        REFERENCES assurance.regulatory_sources(id),
    checked_at TIMESTAMPTZ NOT NULL,
    http_status INTEGER,
    content_sha256 CHAR(64),
    status TEXT NOT NULL
);

CREATE TABLE assurance.report_submissions (
    id UUID PRIMARY KEY,
    report_id UUID NOT NULL
        REFERENCES assurance.sustainability_reports(id),
    destination VARCHAR(100) NOT NULL,
    submitted_by UUID NOT NULL
        REFERENCES assurance.users(id),
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL
        CHECK (status = 'internal_review_requested')
);

GRANT SELECT, INSERT
ON assurance.regulatory_checks TO carbon_app;

GRANT SELECT, INSERT
ON assurance.report_submissions TO carbon_app;
