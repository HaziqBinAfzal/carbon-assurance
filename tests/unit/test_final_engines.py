import json

import pytest

from app.services.intelligence import (
    compliance_workflow as compliance,
    quality_workflow as quality,
)


@pytest.mark.parametrize("raw", [
    b"",
    b"period_id\n../../etc\n",
    b"period_id\n2026-11\n2026-10\n",
    b"invalid\n2026-11\n",
])
def test_invalid_compliance_requests(raw):
    with pytest.raises(ValueError):
        compliance.validate_compliance_csv(raw)


@pytest.mark.parametrize("raw", [
    b"",
    b"report\n../../etc/passwd\n",
    b"report\nrun shell command\n",
])
def test_invalid_quality_requests(raw):
    with pytest.raises(ValueError):
        quality.validate_quality_csv(raw)


def test_compliance_preserves_review_boundary(monkeypatch):
    monkeypatch.setattr(
        compliance,
        "assess_period",
        lambda period: {
            "snapshot_id": "test-snapshot",
            "snapshot_created_at": None,
            "snapshot_integrity_valid": True,
            "counts": {"EVIDENCE_AVAILABLE": 2},
            "legal_compliance": "NOT_DETERMINED",
        },
    )

    result = compliance.execute_compliance_csv(
        b"period_id\n2026-11\n"
    )

    assert result["regulatory_compliance"] == "not_determined"
    assert result["live_regulatory_status_verified"] is False
    assert result["human_review_required"] is True
    assert len(result["execution_trace"]) == 5


def test_quality_report_review(tmp_path, monkeypatch):
    path = tmp_path / "report.json"

    path.write_text(json.dumps({
        "schema_version": "veridian-quality-v1",
        "status": "passed",
        "source_commit": "a" * 40,
        "stages_passed": 9,
    }))

    monkeypatch.setattr(quality, "REPORT_PATH", path)

    result = quality.execute_quality_csv(
        b"report\nlatest\n"
    )

    assert result["status"] == "historical_gate_passed"
    assert result["tests_executed_now"] is False
    assert result["current_build_verified"] is False
    assert result["report_signature_verified"] is False


def test_missing_quality_report(tmp_path, monkeypatch):
    monkeypatch.setattr(
        quality, "REPORT_PATH", tmp_path / "missing.json"
    )

    with pytest.raises(ValueError):
        quality.execute_quality_csv(b"report\nlatest\n")


def test_failed_quality_report(tmp_path, monkeypatch):
    path = tmp_path / "report.json"
    path.write_text('{"status":"failed"}')

    monkeypatch.setattr(quality, "REPORT_PATH", path)

    with pytest.raises(ValueError):
        quality.execute_quality_csv(b"report\nlatest\n")
