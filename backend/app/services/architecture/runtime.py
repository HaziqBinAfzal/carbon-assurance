"""Observed execution statistics from persistent backend records."""


def runtime_statistics(conn):
    sources = {
        "evidence": """
            SELECT COUNT(*) AS total
            FROM assurance.evidence
        """,
        "evidence_anchoring": """
            SELECT status, COUNT(*) AS total
            FROM assurance.evidence_anchor_jobs
            GROUP BY status
        """,
        "telemetry_ingestion": """
            SELECT status, COUNT(*) AS total
            FROM assurance.telemetry_ingestion
            GROUP BY status
        """,
        "intelligence": """
            SELECT analysis_type, COUNT(*) AS total
            FROM assurance.intelligence_analyses
            GROUP BY analysis_type
        """,
        "automation": """
            SELECT job_id, status, COUNT(*) AS total
            FROM assurance.automation_runs
            GROUP BY job_id, status
        """,
        "blockchain_transactions": """
            SELECT status, COUNT(*) AS total
            FROM assurance.blockchain_requests
            GROUP BY status
        """,
        "reporting": """
            SELECT framework, COUNT(*) AS total
            FROM assurance.sustainability_reports
            GROUP BY framework
        """,
        "regulatory_monitoring": """
            SELECT id, monitoring_status,
                   last_checked_at, last_http_status
            FROM assurance.regulatory_sources
            ORDER BY id
        """,
    }

    return {
        name: conn.execute(sql).fetchall()
        for name, sql in sources.items()
    }
