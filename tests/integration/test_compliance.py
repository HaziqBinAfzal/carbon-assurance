import sys

from pathlib import Path

from app.core.database import connect

from app.services.compliance.monitor import classify

from app.services.compliance.assessment import (
    evaluate,
    assess_period,
)

from app.services.compliance.register import SOURCES


security_tests = Path(__file__).resolve().parents[1] / "security"

if str(security_tests) not in sys.path:
    sys.path.insert(0, str(security_tests))

from test_authorization import role_client


def test_official_regulatory_sources():

    assert len(SOURCES) == 3

    for source in SOURCES.values():
        assert source["url"].startswith((
            "https://www.sec.gov/",
            "https://eur-lex.europa.eu/",
        ))


def test_initial_source_capture():
    assert classify(None, "abc") == "BASELINE_CAPTURED"


def test_source_change():
    assert classify("abc", "xyz") == "SOURCE_CHANGED"


def test_unchanged_source():
    assert classify("abc", "abc") == "UNCHANGED"


def test_failed_source_check():
    assert classify("abc", None) == "CHECK_FAILED"


def test_missing_emissions_detected():

    checks = evaluate({})

    assert any(
        c["status"] == "MISSING_EVIDENCE"
        for c in checks
    )


def test_scope3_not_declared_complete():

    checks = evaluate({
        "activity_records": [{"scope": 3}]
    })

    scope3 = next(
        c for c in checks
        if c["id"] == "CSRD-03"
    )

    assert scope3["status"] == "PARTIAL_EVIDENCE"


def test_signature_not_independent_assurance():

    checks = evaluate({
        "activity_records": [
            {"scope": 1},
            {"scope": 2},
            {"scope": 3},
        ]
    })

    assurance = next(
        c for c in checks
        if c["id"] == "CSRD-06"
    )

    assert assurance["status"] == "MISSING_EVIDENCE"


def test_real_snapshot_assessment():

    result = assess_period("2026-11")

    assert result["snapshot_integrity_valid"]
    assert result["legal_compliance"] == "NOT_DETERMINED"
    assert result["counts"]["EVIDENCE_AVAILABLE"] == 4
    assert result["counts"]["PARTIAL_EVIDENCE"] == 1


def test_authorized_compliance_access(role_client):

    client, _ = role_client("sustainability")

    result = client.get(
        "/api/periods/2026-11/compliance"
    )

    assert result.status_code == 200

    assert result.json()["legal_compliance"] == (
        "NOT_DETERMINED"
    )


def test_auditor_period_restriction(role_client):

    client, _ = role_client("auditor")

    assert client.get(
        "/api/periods/2026-11/compliance"
    ).status_code == 200

    assert client.get(
        "/api/periods/2026-10/compliance"
    ).status_code == 403
