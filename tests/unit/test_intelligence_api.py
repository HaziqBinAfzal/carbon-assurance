from decimal import Decimal

import pytest

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.api import intelligence
from app.core.security import current_user


CSV = (
    b"facility,period,activity_type,quantity,unit,"
    b"factor_kg_co2e_per_unit,reported_tco2e\n"
    b"Site A,2026-03,electricity,10000,kWh,0.40,3.00\n"
)

URL = "/api/intelligence/verify/electricity"

HEADERS = {"Content-Type": "text/csv"}


@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(intelligence.router)

    app.dependency_overrides[current_user] = lambda: {
        "id": "TEST-USER",
        "role": "sustainability",
    }

    monkeypatch.setattr(
        intelligence,
        "check_origin",
        lambda request: None,
    )

    with TestClient(app) as test_client:
        yield test_client


def test_success(client):
    response = client.post(
        URL,
        content=CSV,
        headers=HEADERS,
    )

    assert response.status_code == 200

    result = response.json()

    assert Decimal(result["calculated_tco2e"]) == 4
    assert Decimal(result["difference_tco2e"]) == 1
    assert result["finding"] == "understatement"
    assert len(result["execution_trace"]) == 5


def test_wrong_content_type(client):
    response = client.post(
        URL,
        content=CSV,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 415


def test_invalid_evidence(client):
    response = client.post(
        URL,
        content=b"invalid evidence",
        headers=HEADERS,
    )

    assert response.status_code == 422


def test_empty_evidence(client):
    response = client.post(
        URL,
        content=b"",
        headers=HEADERS,
    )

    assert response.status_code == 422


def test_oversized_evidence(client):
    response = client.post(
        URL,
        content=b"x" * (1024 * 1024 + 1),
        headers=HEADERS,
    )

    assert response.status_code == 413


def test_compressed_evidence_rejected(client):
    response = client.post(
        URL,
        content=CSV,
        headers={
            **HEADERS,
            "Content-Encoding": "gzip",
        },
    )

    assert response.status_code == 415


def test_unauthenticated(client):
    def reject():
        raise HTTPException(401, "Authentication required")

    client.app.dependency_overrides[current_user] = reject

    response = client.post(
        URL,
        content=CSV,
        headers=HEADERS,
    )

    assert response.status_code == 401


def test_origin_rejected(client, monkeypatch):
    def reject(request):
        raise HTTPException(403, "Origin rejected")

    monkeypatch.setattr(
        intelligence,
        "check_origin",
        reject,
    )

    response = client.post(
        URL,
        content=CSV,
        headers=HEADERS,
    )

    assert response.status_code == 403


def test_stream_size_limit(client):
    def chunks():
        for _ in range(17):
            yield b"x" * 65536

    response = client.post(
        URL,
        content=chunks(),
        headers=HEADERS,
    )

    assert response.status_code == 413
