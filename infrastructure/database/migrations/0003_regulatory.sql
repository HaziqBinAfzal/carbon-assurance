CREATE TABLE assurance.regulatory_sources (
    id VARCHAR(50) PRIMARY KEY,
    name TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    source_url TEXT NOT NULL,
    last_checked_at TIMESTAMPTZ,
    content_sha256 CHAR(64),
    last_http_status INTEGER,
    monitoring_status TEXT NOT NULL DEFAULT 'not_checked'
);

CREATE TABLE assurance.sustainability_reports (
    id UUID PRIMARY KEY,
    framework VARCHAR(50) NOT NULL,
    evidence_id UUID NOT NULL REFERENCES assurance.evidence(id),
    report JSONB NOT NULL,
    report_sha256 CHAR(64) NOT NULL,
    generated_by UUID NOT NULL REFERENCES assurance.users(id),
    generated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE assurance.report_events (
    id UUID PRIMARY KEY,
    report_id UUID NOT NULL
        REFERENCES assurance.sustainability_reports(id),
    actor_id UUID NOT NULL REFERENCES assurance.users(id),
    event_type VARCHAR(50) NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO assurance.regulatory_sources
(id, name, jurisdiction, source_url)
VALUES
('SEC', 'SEC Climate Disclosure', 'United States',
 'https://www.sec.gov/'),
('CSRD', 'Corporate Sustainability Reporting Directive',
 'European Union',
 'https://eur-lex.europa.eu/eli/dir/2022/2464/oj'),
('GHG', 'GHG Protocol Corporate Standard', 'International',
 'https://ghgprotocol.org/corporate-standard'),
('TCFD', 'Climate-related Financial Disclosures',
 'International', 'https://www.fsb-tcfd.org/');

GRANT SELECT, UPDATE ON assurance.regulatory_sources TO carbon_app;
GRANT SELECT, INSERT ON assurance.sustainability_reports TO carbon_app;
GRANT SELECT, INSERT ON assurance.report_events TO carbon_app;
