import pytest
from pydantic import ValidationError

from app.services.compliance.profiles import RegulatoryProfile

PROFILE = {
    "jurisdiction": "Germany",
    "entity_category": "EU_UNDERTAKING",
    "financial_year_start": 2027,
    "average_employees": 1500,
    "net_turnover_eur": "600000000.00",
    "sec_registrant": False,
    "evidence_reference": "SIMULATED-ANNUAL-REPORT",
}


def test_valid_profile():
    result = RegulatoryProfile(**PROFILE)
    assert result.average_employees == 1500
    assert result.net_turnover_eur == 600000000


@pytest.mark.parametrize("changes", [
    {"jurisdiction": ""},
    {"entity_category": "INVALID"},
    {"financial_year_start": True},
    {"financial_year_start": 2101},
    {"financial_year_start": "2027"},
    {"average_employees": -1},
    {"average_employees": True},
    {"average_employees": 2147483648},
    {"net_turnover_eur": "-1"},
    {"net_turnover_eur": "NaN"},
    {"net_turnover_eur": "Infinity"},
    {"net_turnover_eur": "100.123"},
    {"sec_registrant": "true"},
    {"evidence_reference": "   "},
    {"simulated": False},
    {"updated_by": "unauthorized"},
])
def test_invalid_profile(changes):
    with pytest.raises(ValidationError):
        RegulatoryProfile(**{**PROFILE, **changes})


def test_unknown_measurements():
    result = RegulatoryProfile(**{
        **PROFILE,
        "average_employees": None,
        "net_turnover_eur": None,
        "sec_registrant": None,
    })

    assert result.average_employees is None
    assert result.net_turnover_eur is None
    assert result.sec_registrant is None
