import sys

from copy import deepcopy
from pathlib import Path
from decimal import Decimal

import pytest

from app.services.audit.evidence import evidence_digest

from app.services.audit.signatures import get_signed_package

from app.services.reporting.disclosure import (
    generate_report,
    inventory,
)


security_tests = Path(__file__).resolve().parents[1] / "security"

if str(security_tests) not in sys.path:
    sys.path.insert(0, str(security_tests))

from test_authorization import role_client


@pytest.fixture
def generated():

    return generate_report("2026-11")


@pytest.fixture
def evidence(generated):

    report = generated["report"]

    package = get_signed_package(
        "2026-11",
        report["evidence"]["snapshot_id"],
    )

    return deepcopy(
        package["snapshot"]["evidence"]
    )


def test_report_identity(generated):

    assert generated["report_sha256"] == (
        evidence_digest(generated["report"])
    )


def test_deterministic_report(generated):

    snapshot_id = generated["report"]["evidence"]["snapshot_id"]

    second = generate_report(
        "2026-11",
        snapshot_id,
    )

    assert generated == second


def test_scope1_emissions(generated):

    assert Decimal(
        generated["report"]["ghg_protocol"]["scope1_tco2e"]
    ) == Decimal("120")


def test_scope2_emissions(generated):

    assert Decimal(
        generated["report"]["ghg_protocol"]["scope2_tco2e"]
    ) == Decimal("500")


def test_scope3_emissions(generated):

    assert Decimal(
        generated["report"]["ghg_protocol"]["scope3_tco2e"]
    ) > 0


def test_gross_total_reconciliation(generated):

    ghg = generated["report"]["ghg_protocol"]

    total = sum(
        Decimal(ghg[f"scope{s}_tco2e"])
        for s in (1, 2, 3)
    )

    assert total == Decimal(
        ghg["known_gross_total_tco2e"]
    )


def test_no_credit_deductions(generated):

    assert generated["report"]["ghg_protocol"][
        "credit_deductions_applied"
    ] is False


def test_tcfd_four_pillars(generated):

    assert {
        item["pillar"]
        for item in generated["report"]["tcfd"]
    } == {
        "Governance",
        "Strategy",
        "Risk Management",
        "Metrics and Targets",
    }


def test_missing_governance_not_invented(generated):

    governance = generated["report"]["tcfd"][0]

    assert governance["status"] == "REVIEW_REQUIRED"

    assert governance["missing"]


def test_report_not_legal_certification(generated):

    report = generated["report"]

    assert report["status"] == "DRAFT_REQUIRES_REVIEW"

    assert report["regulatory_readiness"][
        "legal_compliance"
    ] == "NOT_DETERMINED"


def test_invalid_activity_calculation(evidence):

    evidence["activity_records"][0]["quantity"] = "999999999"

    with pytest.raises(ValueError):
        inventory(evidence)


def test_invalid_inventory_total(evidence):

    evidence["emissions"]["known_total_tco2e"] = "1"

    with pytest.raises(ValueError):
        inventory(evidence)


def test_duplicate_activity_rejected(evidence):

    evidence["activity_records"].append(
        evidence["activity_records"][0]
    )

    with pytest.raises(ValueError):
        inventory(evidence)


def test_missing_scope_not_reported_as_zero(evidence):

    records = evidence["activity_records"]

    evidence["activity_records"] = [
        r for r in records
        if int(r["scope"]) != 3
    ]

    emissions = evidence["emissions"]

    emissions["known_total_tco2e"] = str(
        Decimal(emissions["scope1_tco2e"])
        + Decimal(emissions["scope2_tco2e"])
    )

    emissions["scope3_tco2e"] = "0"

    emissions["missing_scopes"] = [3]

    result = inventory(evidence)

    assert result["scope3_tco2e"] is None

    assert result["missing_scopes"] == [3]


def test_unsigned_or_missing_snapshot_rejected():

    with pytest.raises(LookupError):

        generate_report(
            "2026-11",
            "NONEXISTENT-SNAPSHOT",
        )


def test_authorized_report_generation(role_client):

    client, _ = role_client("sustainability")

    response = client.post(
        "/api/periods/2026-11/reports/generate",
        headers={
            "Origin": "http://127.0.0.1:18175"
        },
    )

    assert response.status_code == 200

    assert response.json()["report"]["evidence"][
        "verification"
    ]["verified"]


def test_auditor_reporting_permissions(role_client):

    client, _ = role_client("auditor")

    headers = {
        "Origin": "http://127.0.0.1:18175"
    }

    assert client.post(
        "/api/periods/2026-11/reports/generate",
        headers=headers,
    ).status_code == 200

    assert client.post(
        "/api/periods/2026-10/reports/generate",
        headers=headers,
    ).status_code == 403
