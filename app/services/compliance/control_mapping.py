"""Shared technical controls supporting disclosure requirements."""

from app.services.compliance.controls import evaluate_controls
from app.services.compliance.standards import CATALOG_VERSION

MAPPING_VERSION = "veridian-mapping-v1"

CONTROL_MAPPING = {
    "ESG-001": {
        "standards": ["GHG-CORPORATE"],
        "requirements": [
            "SEC-01", "SEC-02",
            "CSRD-01", "CSRD-02", "CSRD-03",
        ],
        "purpose": "Activity evidence availability",
    },
    "ESG-002": {
        "standards": ["GHG-CORPORATE"],
        "requirements": [],
        "purpose": "Internal activity record integrity",
    },
    "ESG-003": {
        "standards": [
            "GHG-CORPORATE", "GHG-SCOPE2", "GHG-SCOPE3",
        ],
        "requirements": [
            "SEC-01", "SEC-02",
            "CSRD-01", "CSRD-02", "CSRD-03",
        ],
        "purpose": "Emissions calculation accuracy",
    },
    "ESG-004": {
        "standards": ["GHG-CORPORATE", "TCFD"],
        "requirements": [
            "SEC-01", "SEC-02",
            "CSRD-01", "CSRD-02", "CSRD-03",
        ],
        "purpose": "Inventory reconciliation",
    },
    "ESG-005": {
        "standards": ["GHG-CORPORATE"],
        "requirements": [],
        "purpose": "Gross emissions reconciliation",
    },
}


def assess_mapped_controls(evidence):
    results = []

    for control in evaluate_controls(evidence):
        mapping = CONTROL_MAPPING[control["control_id"]]

        results.append({
            **control,
            "standards": list(mapping["standards"]),
            "supported_requirements": list(mapping["requirements"]),
            "purpose": mapping["purpose"],
            "mapping_type": "SUPPORTING_TECHNICAL_CONTROL",
            "legal_compliance": "NOT_DETERMINED",
        })

    counts = {}

    for result in results:
        status = result["status"]
        counts[status] = counts.get(status, 0) + 1

    return {
        "mapping_version": MAPPING_VERSION,
        "catalog_version": CATALOG_VERSION,
        "legal_compliance": "NOT_DETERMINED",
        "applicability": "REQUIRES_HUMAN_REVIEW",
        "counts": counts,
        "controls": results,
    }
