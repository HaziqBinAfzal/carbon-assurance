import pytest

from app.services.intelligence.evidence_assessment import (
    assess_verified_result,
)
from app.services.intelligence.requirement_mapping import (
    fingerprint,
)


@pytest.mark.parametrize("result,expected", [
    ({
        "workflow": "carbon_credit_inspection",
        "peer_consistency": "matched",
        "allocation": None,
        "test_registry_reconciliation": {
            "conflict_count": 1,
            "decision": "BLOCK",
        },
        "execution_trace": [{
            "stage": "ledger_inspection",
            "status": "passed",
        }],
    }, 6),
    ({
        "workflow": "greenwashing_claim_analysis",
        "claims": [{"status": "contradicted"}],
        "contradictions": 1,
        "ml_assessments": [],
        "benchmark": {"status": "assessed"},
    }, 5),
    ({
        "workflow": "evidence_assurance_review",
        "verification": {"verified": True},
    }, 3),
    ({
        "workflow": "software_quality_review",
        "status": "historical_gate_passed",
        "quality_report": {
            "status": "passed",
            "stages_passed": 9,
        },
    }, 3),
])
def test_additional_comparison(result, expected):
    assessment = assess_verified_result(result)
    comparison = assessment["evidence_comparison"]

    assert len(comparison["comparisons"]) == expected
    assert comparison["result_sha256"] == fingerprint(result)

    assert comparison["comparison_sha256"] == fingerprint({
        k: v for k, v in comparison.items()
        if k != "comparison_sha256"
    })

    assert comparison["legal_compliance"] == "NOT_DETERMINED"
    assert comparison["independent_assurance"] == "NOT_GRANTED"
    assert comparison["human_review_required"] is True
    assert all(
        item["formal_clause_assessment"] == "NOT_PERFORMED"
        for item in comparison["comparisons"]
    )
