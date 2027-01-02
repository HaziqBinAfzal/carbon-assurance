from app.services.regulatory.reporting import generate_report


def test_policy_screening_never_claims_compliance():
    report = generate_report("TCFD", "demo", "a" * 64, {"measurements": [{"scope": 1, "kg_co2e": 1}]})
    for result in report["policy_screening"]["jurisdictions"].values():
        assert result["compliance"] == "not_determined"
        assert result["missing_scope_evidence"] == [2, 3]
    assert report["disclosure_sections"]["governance"]["required_evidence"]
