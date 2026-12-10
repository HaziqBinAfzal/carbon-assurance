from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app
from app.core.schema import initialize
from app.core.seed import seed



def test_company(authorized_client):
    data = authorized_client.get("/api/companies").json()
    assert len(data) == 1
    assert data[0]["id"] == "APEX"


def test_reporting_periods(authorized_client):
    data = authorized_client.get("/api/periods").json()
    assert {"2026-10", "2026-11"}.issubset(
        {p["id"] for p in data}
    )


def test_factors(authorized_client):
    data = authorized_client.get("/api/factors").json()
    assert len(data) == 3
    assert all(f["simulated"] for f in data)


def test_current_evidence(authorized_client):
    response = authorized_client.get("/api/periods/2026-11/evidence")
    assert response.status_code == 200

    data = response.json()
    records = data["activity_records"]

    assert len(records) == 5

    electricity = next(
        r for r in records if r["scope"] == 2
    )

    assert Decimal(str(electricity["quantity"])) == 1250000
    assert electricity["factor_version"] == "DEMO-v1"

    assert len(data["claims"]) == 1
    assert Decimal(str(
        data["claims"][0]["claimed_change_pct"]
    )) == -20


def test_baseline_evidence(authorized_client):
    data = authorized_client.get(
        "/api/periods/2026-10/evidence"
    ).json()

    electricity = next(
        r for r in data["activity_records"]
        if r["scope"] == 2
    )

    assert Decimal(str(electricity["quantity"])) == 1000000


def test_unknown_period(authorized_client):
    response = authorized_client.get("/api/periods/unknown/evidence")
    assert response.status_code == 404


def test_seed_is_idempotent(authorized_client):
    initialize()
    seed()
    seed()

    data = authorized_client.get(
        "/api/periods/2026-11/evidence"
    ).json()

    assert len(data["activity_records"]) == 5
    assert len(data["claims"]) == 1
