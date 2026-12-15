from app.services.compliance.assessment import evaluate


def evidence():
    return {
        "activity_records": [{
            "id": "ACT-001",
            "scope": 2,
            "quantity": "10000",
            "kg_co2e_per_unit": "0.4",
            "emissions_tco2e": "4",
        }],
        "emissions": {
            "scope1_tco2e": "0",
            "scope2_tco2e": "4",
            "scope3_tco2e": "0",
            "known_total_tco2e": "4",
            "missing_scopes": [1, 3],
            "credit_deductions_applied": False,
        },
    }


def check(data, requirement="SEC-02"):
    return next(
        item for item in evaluate(data)
        if item["id"] == requirement
    )


def test_valid_evidence():
    result = check(evidence())
    assert result["status"] == "EVIDENCE_AVAILABLE"
    assert result["blocking_controls"] == []


def test_incorrect_calculation():
    data = evidence()
    data["activity_records"][0]["emissions_tco2e"] = "3"
    result = check(data)
    assert result["status"] == "REVIEW_REQUIRED"
    assert "ESG-003" in result["blocking_controls"]


def test_duplicate_records():
    data = evidence()
    data["activity_records"] *= 2
    assert check(data)["status"] == "REVIEW_REQUIRED"


def test_incorrect_inventory():
    data = evidence()
    data["emissions"]["known_total_tco2e"] = "5"
    result = check(data)
    assert result["status"] == "REVIEW_REQUIRED"
    assert "ESG-004" in result["blocking_controls"]


def test_malformed_records():
    assert check({
        "activity_records": [None, {}, "invalid"]
    })["status"] == "MISSING_EVIDENCE"


def test_missing_scope():
    assert check(
        evidence(), "CSRD-03"
    )["status"] == "MISSING_EVIDENCE"


def test_no_automatic_legal_compliance():
    for result in evaluate(evidence()):
        assert result["legal_compliance"] == "NOT_DETERMINED"
