from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app


def test_anonymous_ml():
    with TestClient(app) as client:

        assert client.get(
            "/api/periods/2026-11/freight-estimates"
        ).status_code == 401


def test_registered_model(authorized_client):

    response = authorized_client.get(
        "/api/periods/2026-11/freight-estimates"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["models"]) == 1
    assert len(data["estimates"]) == 3
    assert data["models"][0]["metrics"]["synthetic_data"]


def test_inventory_integration(authorized_client):

    data = authorized_client.get(
        "/api/periods/2026-11/freight-estimates"
    ).json()

    inventory = authorized_client.get(
        "/api/periods/2026-11/inventory"
    ).json()

    total = sum(
        Decimal(str(row["prediction"]["estimated_kgco2e"]))
        for row in data["estimates"]
    ) / 1000

    actual = Decimal(
        str(inventory["scope3_tco2e"])
    )

    assert abs(actual - total) < Decimal("0.000001")


def test_historical_scope3_missing(authorized_client):

    inventory = authorized_client.get(
        "/api/periods/2026-10/inventory"
    ).json()

    assert inventory["scope3_tco2e"] is None
