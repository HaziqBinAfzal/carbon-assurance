"""Versioned authoritative standards reference catalog."""

CATALOG_VERSION = "2026-12-14-v3"

STANDARDS = {
    "GHG-CORPORATE": {
        "framework": "GHG Protocol",
        "reference": "Corporate Accounting and Reporting Standard",
        "url": "https://ghgprotocol.org/corporate-standard",
        "category": "ACCOUNTING_STANDARD",
        "review_status": "SOURCE_REVIEW_REQUIRED",
    },
    "GHG-SCOPE2": {
        "framework": "GHG Protocol",
        "reference": "Scope 2 Guidance",
        "url": "https://ghgprotocol.org/scope-2-guidance",
        "category": "ACCOUNTING_STANDARD",
        "review_status": "SOURCE_REVIEW_REQUIRED",
    },
    "GHG-SCOPE3": {
        "framework": "GHG Protocol",
        "reference": "Corporate Value Chain Scope 3 Standard",
        "url": "https://ghgprotocol.org/corporate-value-chain-scope-3-standard",
        "category": "ACCOUNTING_STANDARD",
        "review_status": "SOURCE_REVIEW_REQUIRED",
    },
    "TCFD": {
        "framework": "TCFD",
        "reference": "TCFD Recommendations",
        "url": "https://www.ifrs.org/sustainability/tcfd/",
        "category": "DISCLOSURE_FRAMEWORK",
        "pillars": (
            "Governance",
            "Strategy",
            "Risk Management",
            "Metrics and Targets",
        ),
        "review_status": "SOURCE_REVIEW_REQUIRED",
    },
    "SEC-CLIMATE": {
        "framework": "SEC",
        "reference": "Release 33-11421",
        "url": "https://www.sec.gov/rules-regulations/2026/05/s7-2026-19",
        "category": "REGULATORY_PROPOSAL",
        "status": "RESCISSION_PROPOSED",
        "source_checked_on": "2026-12-14",
        "proposal_document_confirmed": True,
        "review_status": "SOURCE_REVIEW_REQUIRED",
        "mandatory_applicability": "NOT_DETERMINED",
    },
    "EU-CSRD": {
        "framework": "CSRD",
        "reference": "Directive (EU) 2026/470",
        "url": "https://eur-lex.europa.eu/eli/dir/2026/470/oj",
        "category": "EU_DIRECTIVE",
        "status": "AMENDED",
        "review_status": "SOURCE_REVIEW_REQUIRED",
        "mandatory_applicability": "NOT_DETERMINED",
    },
    "EU-ESRS-2026": {
        "framework": "ESRS",
        "reference": "Delegated Regulation (EU) 2026/1563",
        "url": "https://eur-lex.europa.eu/eli/reg_del/2026/1563/oj",
        "category": "EU_REGULATION",
        "effective_from": "2026-11-10",
        "financial_year_application_from": "2027-01-01",
        "transitional_options_2026": True,
        "review_status": "SOURCE_REVIEW_REQUIRED",
        "mandatory_applicability": "NOT_DETERMINED",
    },
}


def get_catalog():
    from copy import deepcopy

    return {
        "catalog_version": CATALOG_VERSION,
        "standards": deepcopy(STANDARDS),
        "legal_compliance": "NOT_DETERMINED",
        "legal_review_required": True,
    }
