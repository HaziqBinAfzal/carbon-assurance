import pytest

from app.services.compliance.applicability import assess_applicability


PROFILE = {
    "entity_category": "EU_UNDERTAKING",
    "financial_year_start": 2027,
    "average_employees": 1500,
    "net_turnover_eur": "600000000",
}


@pytest.mark.parametrize("changes, expected", [
    ({}, "THRESHOLDS_MET"),
    ({"average_employees": 1000}, "THRESHOLDS_NOT_MET"),
    ({"average_employees": 1001}, "THRESHOLDS_MET"),
    ({"net_turnover_eur": "450000000"}, "THRESHOLDS_NOT_MET"),
    ({"net_turnover_eur": "450000001"}, "THRESHOLDS_MET"),
    ({"financial_year_start": 2026}, "NOT_DETERMINED"),
    ({"entity_category": "NON_EU"}, "NOT_DETERMINED"),
    ({"average_employees": True}, "NOT_DETERMINED"),
    ({"average_employees": -1}, "NOT_DETERMINED"),
    ({"net_turnover_eur": "NaN"}, "NOT_DETERMINED"),
    ({"net_turnover_eur": "Infinity"}, "NOT_DETERMINED"),
    ({"net_turnover_eur": "-1"}, "NOT_DETERMINED"),
    ({"net_turnover_eur": None}, "NOT_DETERMINED"),
])
def test_csrd_thresholds(changes, expected):
    result = assess_applicability({**PROFILE, **changes})
    assert result["frameworks"]["CSRD"]["threshold_result"] == expected
    assert result["legal_compliance"] == "NOT_DETERMINED"
    assert result["legal_review_required"] is True


@pytest.mark.parametrize("profile", [None, {}, [], "invalid"])
def test_missing_profile(profile):
    result = assess_applicability(profile)
    assert result["frameworks"]["CSRD"]["threshold_result"] == "NOT_DETERMINED"


def test_sec_not_automatically_enforced():
    result = assess_applicability({"sec_registrant": True})
    assert result["frameworks"]["SEC"]["enforcement"] == "NOT_DETERMINED"
