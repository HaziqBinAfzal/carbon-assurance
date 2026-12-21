REGISTER_VERSION = "2026-12-21-v2"

SOURCES = {
    "SEC-CLIMATE": {
        "framework": "SEC Climate Disclosure",
        "jurisdiction": "United States",
        "reference": "SEC Release 33-11421",
        "status": "RESCISSION_PROPOSED",
        "url": (
            "https://www.sec.gov/rules-regulations/"
            "2026/05/s7-2026-19"
        ),
        "context": (
            "2024 rules stayed; rescission proposed "
            "on 29 May 2026. Current legal status "
            "requires human confirmation."
        ),
    },
    "EU-CSRD": {
        "framework": "Corporate Sustainability Reporting Directive",
        "jurisdiction": "European Union",
        "reference": "Directive (EU) 2026/470",
        "status": "AMENDED",
        "url": (
            "https://eur-lex.europa.eu/legal-content/"
            "EN/TXT/?uri=CELEX:32026L0470"
        ),
        "context": (
            "Applicability depends on company characteristics, "
            "reporting year and national implementation."
        ),
    },
    "EU-ESRS": {
        "framework": "European Sustainability Reporting Standards",
        "jurisdiction": "European Union",
        "reference": "Delegated Regulation (EU) 2026/1563",
        "status": "REVISED",
        "url": (
            "https://eur-lex.europa.eu/legal-content/"
            "EN/TXT/?uri=CELEX:32026R1563"
        ),
        "context": (
            "Revised standards and transitional provisions "
            "require reporting-year-specific review."
        ),
    },
}


REQUIREMENTS = [
    {
        "id": "SEC-01",
        "framework": "SEC",
        "requirement": "Scope 1 emissions evidence",
        "evidence": "scope1",
    },
    {
        "id": "SEC-02",
        "framework": "SEC",
        "requirement": "Scope 2 emissions evidence",
        "evidence": "scope2",
    },
    {
        "id": "SEC-03",
        "framework": "SEC",
        "requirement": "Material climate risk disclosures",
        "evidence": "manual",
    },
    {
        "id": "SEC-04",
        "framework": "SEC",
        "requirement": "Climate-related financial impacts",
        "evidence": "manual",
    },
    {
        "id": "SEC-05",
        "framework": "SEC",
        "requirement": "Governance and oversight",
        "evidence": "manual",
    },
    {
        "id": "CSRD-01",
        "framework": "CSRD/ESRS",
        "requirement": "Scope 1 emissions evidence",
        "evidence": "scope1",
    },
    {
        "id": "CSRD-02",
        "framework": "CSRD/ESRS",
        "requirement": "Scope 2 emissions evidence",
        "evidence": "scope2",
    },
    {
        "id": "CSRD-03",
        "framework": "CSRD/ESRS",
        "requirement": "Scope 3 emissions evidence",
        "evidence": "scope3",
    },
    {
        "id": "CSRD-04",
        "framework": "CSRD/ESRS",
        "requirement": "Double materiality assessment",
        "evidence": "manual",
    },
    {
        "id": "CSRD-05",
        "framework": "CSRD/ESRS",
        "requirement": "Climate transition planning",
        "evidence": "manual",
    },
    {
        "id": "CSRD-06",
        "framework": "CSRD/ESRS",
        "requirement": "Independent assurance",
        "evidence": "assurance",
    },
]


# Candidate disclosure readiness checks.
# These are not formal legal clause assessments.

REQUIREMENTS += [
    {
        "id": "TCFD-01",
        "framework": "TCFD",
        "requirement": "Climate governance and oversight",
        "evidence": "manual",
    },
    {
        "id": "TCFD-02",
        "framework": "TCFD",
        "requirement": "Climate strategy and resilience",
        "evidence": "manual",
    },
    {
        "id": "TCFD-03",
        "framework": "TCFD",
        "requirement": "Climate risk management",
        "evidence": "manual",
    },
    {
        "id": "TCFD-04",
        "framework": "TCFD",
        "requirement": "Climate metrics and targets",
        "evidence": "manual",
    },
]
