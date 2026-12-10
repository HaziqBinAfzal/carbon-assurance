import pytest

from app.services.analytics.nlp_engine import extract_claims


@pytest.mark.parametrize("text,expected", [
    ("Scope 2 emissions decreased by 20%.", -20),
    ("Scope 1 emissions increased by 9.09%.", 9.09),
    ("Our Scope 3 emissions fell by 15 percent.", -15),
])
def test_numeric_extraction(text, expected):

    result = extract_claims(text)[0]

    assert result["type"] == "quantitative_emissions_change"
    assert result["claimed_change_pct"] == expected


@pytest.mark.parametrize("text,expected", [
    ("We aim to reduce emissions by 30%.", "future_target"),
    ("We are carbon neutral.", "neutrality_claim"),
    ("Scope 2 emissions did not decrease by 20%.",
     "unresolved_environmental_claim"),
    ("Scope 2 emissions decreased by 150%.",
     "invalid_quantitative_claim"),
])
def test_claim_categories(text, expected):

    assert extract_claims(text)[0]["type"] == expected


def test_non_environmental():

    assert extract_claims("Annual meeting completed.") == []


def test_multiple_claims():

    assert len(extract_claims(
        "Scope 2 emissions decreased by 20%. "
        "We are carbon neutral."
    )) == 2


@pytest.mark.parametrize("text", ["", "a" * 30001])
def test_invalid_report(text):

    with pytest.raises(ValueError):
        extract_claims(text)
