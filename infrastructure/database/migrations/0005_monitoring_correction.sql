UPDATE assurance.regulatory_sources
SET content_sha256 = NULL,
    monitoring_status = 'requires_recheck'
WHERE last_http_status IS DISTINCT FROM 200;
