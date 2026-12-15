from unittest.mock import MagicMock, patch

from app.services.compliance.controls import CONTROLS
from app.services.compliance.control_mapping import (
    CONTROL_MAPPING,
    assess_mapped_controls,
)
from app.services.compliance.standards import STANDARDS
from app.services.compliance.register import REQUIREMENTS
from app.services.compliance.assessment import assess_period
from app.services.audit.evidence import evidence_digest


def test_all_controls_mapped():
    assert set(CONTROL_MAPPING) == {
        control_id for control_id, _ in CONTROLS
    }


def test_valid_standard_references():
    for mapping in CONTROL_MAPPING.values():
        assert set(mapping["standards"]) <= set(STANDARDS)


def test_valid_requirement_references():
    ids = {item["id"] for item in REQUIREMENTS}

    for mapping in CONTROL_MAPPING.values():
        assert set(mapping["requirements"]) <= ids


def test_missing_evidence():
    result = assess_mapped_controls(None)
    assert result["counts"] == {"MISSING_EVIDENCE": 5}


def test_no_automatic_legal_compliance():
    result = assess_mapped_controls(None)

    assert result["legal_compliance"] == "NOT_DETERMINED"
    assert result["applicability"] == "REQUIRES_HUMAN_REVIEW"

    for control in result["controls"]:
        assert control["legal_compliance"] == "NOT_DETERMINED"


def test_mapping_metadata():
    result = assess_mapped_controls(None)

    for control in result["controls"]:
        assert control["standards"]
        assert control["control_version"]
        assert control["corrective_action"]
        assert control["mapping_type"] == (
            "SUPPORTING_TECHNICAL_CONTROL"
        )


def assessment(snapshot):
    with patch(
        "app.services.compliance.assessment.connect"
    ) as connect:
        cursor = MagicMock()
        connection = connect.return_value.__enter__.return_value
        connection.cursor.return_value.__enter__.return_value = cursor
        cursor.fetchone.return_value = snapshot

        return assess_period("TEST-PERIOD")


def test_missing_snapshot():
    result = assessment(None)

    assert result["snapshot_integrity_valid"] is False
    assert result["technical_verification"]["counts"] == {
        "MISSING_EVIDENCE": 5
    }


def test_tampered_snapshot():
    result = assessment({
        "id": "TEST-SNAPSHOT",
        "evidence": {"activity_records": [{"scope": 2}]},
        "content_sha256": "invalid",
        "created_at": None,
    })

    assert result["snapshot_integrity_valid"] is False
    assert result["technical_verification"]["counts"] == {
        "MISSING_EVIDENCE": 5
    }


def test_valid_snapshot():
    evidence = {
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

    result = assessment({
        "id": "TEST-SNAPSHOT",
        "evidence": evidence,
        "content_sha256": evidence_digest(evidence),
        "created_at": None,
    })

    assert result["snapshot_integrity_valid"] is True
    assert result["technical_verification"]["counts"] == {
        "PASSED": 5
    }
    assert result["legal_compliance"] == "NOT_DETERMINED"
