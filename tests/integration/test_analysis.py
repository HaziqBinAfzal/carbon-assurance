from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app



def test_november_inventory(authorized_client):
    response = authorized_client.get(
        "/api/periods/2026-11/inventory"
    )
    assert response.status_code == 200

    data = response.json()

    assert Decimal(str(data["scope1_tco2e"])) == 120
    assert Decimal(str(data["scope2_tco2e"])) == 500
    scope3 = Decimal(str(data["scope3_tco2e"]))
    total = Decimal(str(data["known_total_tco2e"]))

    assert scope3 > 0
    assert abs(total - (620 + scope3)) < Decimal("0.000001")
    assert data["missing_scopes"] == []
    assert data["all_three_scopes_have_records"] is True


def test_october_inventory(authorized_client):
    data = authorized_client.get(
        "/api/periods/2026-10/inventory"
    ).json()

    assert Decimal(str(data["scope1_tco2e"])) == 110
    assert Decimal(str(data["scope2_tco2e"])) == 400


def test_claim_discrepancy(authorized_client):
    response = authorized_client.post(
        "/api/periods/2026-11/analyze"
    )

    assert response.status_code == 200

    result = response.json()["results"][0]

    assert result["result"] == "claim_discrepancy"

    details = result["details"]

    assert Decimal(details["actual_change_pct"]) == 25
    assert Decimal(details["claimed_change_pct"]) == -20
    assert Decimal(details["discrepancy_pp"]) == 45
    assert details["human_review_required"] is True
    assert len(details["baseline_evidence"]) == 1
    assert len(details["current_evidence"]) == 1


def test_duplicate_prevention(authorized_client):
    url = "/api/periods/2026-11/analyze"

    first = authorized_client.post(url).json()["results"][0]
    second = authorized_client.post(url).json()["results"][0]

    assert first["finding_id"] == second["finding_id"]

    findings = authorized_client.get(
        "/api/periods/2026-11/findings"
    ).json()

    matching = [
        f for f in findings
        if f["id"] == first["finding_id"]
    ]

    assert len(matching) == 1
    assert matching[0]["severity"] == "high"


def test_unknown_period(authorized_client):
    assert authorized_client.get(
        "/api/periods/unknown/inventory"
    ).status_code == 404

    assert authorized_client.post(
        "/api/periods/unknown/analyze"
    ).status_code == 404
