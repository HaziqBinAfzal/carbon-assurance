""" Preliminary regulatory applicability screening."""

from decimal import Decimal, DecimalException

APPLICABILITY_VERSION = "veridian-applicability-v1"


def assess_applicability(profile=None):
    profile = profile if isinstance(profile, dict) else {}

    employees = profile.get("average_employees")
    turnover = profile.get("net_turnover_eur")
    year = profile.get("financial_year_start")
    entity = profile.get("entity_category")

    csrd_status = "REVIEW_REQUIRED"
    threshold_result = "NOT_DETERMINED"

    if (
        entity == "EU_UNDERTAKING"
        and type(year) is int
        and year >= 2027
        and type(employees) is int
        and employees >= 0
        and turnover is not None
    ):
        try:
            revenue = Decimal(str(turnover))

            if revenue.is_finite() and revenue >= 0:
                threshold_result = (
                    "THRESHOLDS_MET"
                    if employees > 1000
                    and revenue > Decimal("450000000")
                    else "THRESHOLDS_NOT_MET"
                )
        except (DecimalException, ValueError, TypeError):
            pass

    return {
        "version": APPLICABILITY_VERSION,
        "legal_compliance": "NOT_DETERMINED",
        "frameworks": {
            "SEC": {
                "status": "REVIEW_REQUIRED",
                "sec_registrant": profile.get("sec_registrant"),
                "rule_status": "RESCISSION_PROPOSED",
                "reference": "SEC Release 33-11421",
                "enforcement": "NOT_DETERMINED",
            },
            "CSRD": {
                "status": csrd_status,
                "threshold_result": threshold_result,
                "reference": "Directive (EU) 2026/470",
                "clause": "Article 2(4)(a)",
                "national_implementation_review": True,
                "exemptions_review": True,
            },
            "GHG_PROTOCOL": {
                "status": "ACCOUNTING_FRAMEWORK",
            },
            "TCFD": {
                "status": "DISCLOSURE_FRAMEWORK",
            },
        },
        "legal_review_required": True,
    }
