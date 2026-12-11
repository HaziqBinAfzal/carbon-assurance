"""Opt-in live Ollama and authenticated verification test."""

import os
from decimal import Decimal

import pytest

from app.core.database import connect

from tests.integration.test_intelligence_http import (
    account_factory,
    database_guard,
    login,
    create_session,
    run_count,
    HEADERS,
    RAW,
    BASE,
)

from fastapi.testclient import TestClient
from app.main import app


@pytest.mark.skipif(
    os.environ.get("VERIDIAN_LIVE_AI") != "1",
    reason="Live AI integration requires explicit opt-in",
)
def test_live_ai_verification(account_factory):
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"

    account = account_factory()

    with TestClient(app) as client:
        login(client, account)

        session_id = create_session(client)
        url = f"{BASE}/{session_id}"

        response = client.post(
            url + "/plan",
            content=RAW,
            headers=HEADERS,
        )

        assert response.status_code == 200, response.text

        proposal = response.json()

        assert proposal["plan"]["model"] == "qwen3.5:4b"
        assert proposal["plan"]["intent"] == (
            "verify_scope2_electricity"
        )

        assert proposal["plan"]["advisory"] is True
        assert proposal["execution_authorized"] is False
        assert proposal["decision"] == "confirmation_required"
        assert run_count(session_id) == 0

        assert "no-store" in response.headers.get(
            "cache-control", ""
        )

        print("PASS: Live Qwen classification")
        print(
            "Planner latency:",
            proposal["plan"]["duration_ms"],
            "ms",
        )

        token = proposal["confirmation"]["confirmation_token"]

        response = client.post(
            url + "/execute",
            content=RAW,
            headers={
                **HEADERS,
                "X-Veridian-Confirmation": token,
            },
        )

        assert response.status_code == 201, response.text

        execution = response.json()
        result = execution["result"]

        assert execution["run_id"]
        assert execution["evidence_id"]

        assert result["workflow"] == (
            "scope2_electricity_verification"
        )

        assert result["status"] == "discrepancy_detected"
        assert result["finding"] == "understatement"

        assert Decimal(result["calculated_tco2e"]) == Decimal("4")
        assert Decimal(result["reported_tco2e"]) == Decimal("3")
        assert Decimal(result["difference_tco2e"]) == Decimal("1")

        assert Decimal(
            result["difference_percent_of_calculated"]
        ) == Decimal("25")

        assert result["factor_status"] == "user_supplied_unverified"
        assert result["independent_assurance"] == "not_granted"
        assert result["regulatory_compliance"] == "not_determined"
        assert result["credit_deductions_applied"] is False

        assert result["evidence_sha256"] == (
            "1c0d57ce1bb20474f89ee41a96c6ebe636"
            "0b57144f81a86a50db59b9eea9577b"
        )

        assert len(result["execution_trace"]) == 5
        assert run_count(session_id) == 1

        print("PASS: Numerical verification")
        print("PASS: Evidence integrity")
        print("PASS: Assurance boundaries")
        print("PASS: Persistent execution")

        history = client.get(url)

        assert history.status_code == 200
        assert token not in history.text

        replay = client.post(
            url + "/execute",
            content=RAW,
            headers={
                **HEADERS,
                "X-Veridian-Confirmation": token,
            },
        )

        assert replay.status_code == 409
        assert run_count(session_id) == 1

        print("PASS: Replay rejected")

        logout = client.post(
            "/api/auth/logout",
            headers={"Origin": "http://testserver"},
        )

        assert logout.status_code == 200
        assert client.get(url).status_code == 401

        print("PASS: Login revoked")
        print("SUCCESS: Live AI verification completed")


@pytest.mark.skipif(
    os.environ.get("VERIDIAN_LIVE_AI") != "1",
    reason="Live AI integration requires explicit opt-in",
)
def test_live_ai_scope1_verification(account_factory):
    import hashlib

    from tests.integration.test_intelligence_http import (
        GAS_RAW,
        GAS_HEADERS,
    )

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"

    account = account_factory()

    with TestClient(app) as client:
        login(client, account)

        session_id = create_session(client)
        url = f"{BASE}/{session_id}"

        response = client.post(
            url + "/plan",
            content=GAS_RAW,
            headers=GAS_HEADERS,
        )

        assert response.status_code == 200, response.text

        proposal = response.json()

        assert proposal["plan"]["model"] == "qwen3.5:4b"

        assert proposal["plan"]["intent"] == (
            "verify_scope1_emissions"
        )

        assert proposal["plan"]["advisory"] is True
        assert proposal["execution_authorized"] is False
        assert proposal["decision"] == "confirmation_required"

        assert run_count(session_id) == 0

        confirmation = proposal["confirmation"]

        assert confirmation["workflow"] == (
            "scope1_natural_gas_verification"
        )

        print("PASS: Live Scope 1 classification")

        print(
            "Planner latency:",
            proposal["plan"]["duration_ms"],
            "ms",
        )

        token = confirmation["confirmation_token"]

        headers = {
            **GAS_HEADERS,
            "X-Veridian-Confirmation": token,
        }

        response = client.post(
            url + "/execute",
            content=GAS_RAW,
            headers=headers,
        )

        assert response.status_code == 201, response.text

        execution = response.json()
        result = execution["result"]

        assert execution["run_id"]
        assert execution["evidence_id"]

        assert result["scope"] == 1

        assert result["workflow"] == (
            "scope1_natural_gas_verification"
        )

        assert result["status"] == "discrepancy_detected"
        assert result["finding"] == "understatement"

        assert Decimal(
            result["calculated_tco2e"]
        ) == Decimal("1")

        assert Decimal(
            result["reported_tco2e"]
        ) == Decimal("0.8")

        assert Decimal(
            result["difference_tco2e"]
        ) == Decimal("0.2")

        assert Decimal(
            result["difference_percent_of_calculated"]
        ) == Decimal("20")

        assert result["factor_status"] == (
            "user_supplied_unverified"
        )

        assert result["organizational_boundary_verified"] is False

        assert result["independent_assurance"] == "not_granted"

        assert result["regulatory_compliance"] == "not_determined"

        assert result["credit_deductions_applied"] is False

        assert result["evidence_sha256"] == (
            hashlib.sha256(GAS_RAW).hexdigest()
        )

        assert len(result["execution_trace"]) == 5
        assert run_count(session_id) == 1

        print("PASS: Scope 1 numerical verification")
        print("PASS: Evidence integrity")
        print("PASS: Organizational boundary safeguards")
        print("PASS: Assurance boundaries")
        print("PASS: Persistent execution")

        history = client.get(url)

        assert history.status_code == 200
        assert token not in history.text

        runs = history.json()["runs"]

        assert len(runs) == 1

        assert runs[0]["workflow"] == (
            "scope1_natural_gas_verification"
        )

        replay = client.post(
            url + "/execute",
            content=GAS_RAW,
            headers=headers,
        )

        assert replay.status_code == 409
        assert run_count(session_id) == 1

        print("PASS: Replay rejected")

        logout = client.post(
            "/api/auth/logout",
            headers={"Origin": "http://testserver"},
        )

        assert logout.status_code == 200
        assert client.get(url).status_code == 401

        print("PASS: Login revoked")
        print("SUCCESS: Live Scope 1 verification completed")


@pytest.mark.skipif(
    os.environ.get("VERIDIAN_LIVE_AI") != "1",
    reason="Live AI integration requires explicit opt-in",
)
def test_live_ai_scope3_estimation(account_factory):
    import hashlib

    from tests.integration.test_intelligence_http import (
        FREIGHT_RAW,
        FREIGHT_HEADERS,
    )

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"

    account = account_factory()

    with TestClient(app) as client:
        login(client, account)

        session_id = create_session(client)
        url = f"{BASE}/{session_id}"

        response = client.post(
            url + "/plan",
            content=FREIGHT_RAW,
            headers=FREIGHT_HEADERS,
        )

        assert response.status_code == 200, response.text

        proposal = response.json()

        assert proposal["plan"]["model"] == "qwen3.5:4b"
        assert proposal["plan"]["intent"] == (
            "estimate_scope3_emissions"
        )

        assert proposal["plan"]["advisory"] is True
        assert proposal["execution_authorized"] is False
        assert proposal["decision"] == "confirmation_required"
        assert run_count(session_id) == 0

        confirmation = proposal["confirmation"]

        assert confirmation["workflow"] == (
            "scope3_freight_estimation"
        )

        print("PASS: Live Scope 3 classification")
        print(
            "Planner latency:",
            proposal["plan"]["duration_ms"],
            "ms",
        )

        token = confirmation["confirmation_token"]

        headers = {
            **FREIGHT_HEADERS,
            "X-Veridian-Confirmation": token,
        }

        response = client.post(
            url + "/execute",
            content=FREIGHT_RAW,
            headers=headers,
        )

        assert response.status_code == 201, response.text

        execution = response.json()
        result = execution["result"]

        assert execution["run_id"]
        assert execution["evidence_id"]

        assert result["scope"] == 3
        assert result["workflow"] == (
            "scope3_freight_estimation"
        )

        assert result["emissions_type"] == "model_estimated"

        estimate = Decimal(result["estimated_tco2e"])
        baseline = Decimal(result["baseline_tco2e"])

        assert estimate == pytest.approx(
            Decimal("2.3482604"),
            abs=Decimal("0.000001"),
        )

        assert baseline == Decimal("1.836")

        interval = result["prediction_interval"]

        lower = Decimal(interval["lower_tco2e"])
        upper = Decimal(interval["upper_tco2e"])

        assert 0 <= lower <= estimate <= upper

        assert result["inventory_updated"] is False
        assert result["independent_assurance"] == "not_granted"

        assert hashlib.sha256(
            FREIGHT_RAW
        ).hexdigest() in response.text

        assert result["execution_trace"]
        assert run_count(session_id) == 1

        print("PASS: Actual Random Forest estimation")
        print("Estimated emissions:", estimate, "tCO2e")
        print("Conventional baseline:", baseline, "tCO2e")
        print("Prediction interval:", lower, upper)
        print("PASS: Evidence integrity")
        print("PASS: Assurance boundaries")

        history = client.get(url)

        assert history.status_code == 200
        assert token not in history.text
        assert "synthetic training data" in history.text

        runs = history.json()["runs"]

        assert len(runs) == 1
        assert runs[0]["workflow"] == (
            "scope3_freight_estimation"
        )

        replay = client.post(
            url + "/execute",
            content=FREIGHT_RAW,
            headers=headers,
        )

        assert replay.status_code == 409
        assert run_count(session_id) == 1

        print("PASS: Replay rejected")

        logout = client.post(
            "/api/auth/logout",
            headers={"Origin": "http://testserver"},
        )

        assert logout.status_code == 200
        assert client.get(url).status_code == 401

        print("PASS: Login revoked")
        print("SUCCESS: Live Scope 3 estimation completed")


@pytest.mark.skipif(
    os.environ.get("VERIDIAN_LIVE_AI") != "1",
    reason="Live AI integration requires explicit opt-in",
)
def test_live_ai_scope3_estimation(account_factory, monkeypatch):
    import hashlib

    from app.services.intelligence import scope3_adapter

    from tests.integration.test_intelligence_http import (
        FREIGHT_RAW,
        FREIGHT_HEADERS,
    )

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"

    original = scope3_adapter.fm.estimate
    inference_calls = []

    def tracked_estimate(*args, **kwargs):
        inference_calls.append("inference")
        return original(*args, **kwargs)

    monkeypatch.setattr(
        scope3_adapter.fm,
        "estimate",
        tracked_estimate,
    )

    account = account_factory()

    with TestClient(app) as client:
        login(client, account)

        session_id = create_session(client)
        url = f"{BASE}/{session_id}"

        response = client.post(
            url + "/plan",
            content=FREIGHT_RAW,
            headers=FREIGHT_HEADERS,
        )

        assert response.status_code == 200, response.text

        proposal = response.json()

        assert proposal["plan"]["model"] == "qwen3.5:4b"

        assert proposal["plan"]["intent"] == (
            "estimate_scope3_emissions"
        )

        assert proposal["plan"]["advisory"] is True
        assert proposal["execution_authorized"] is False
        assert proposal["decision"] == "confirmation_required"

        assert inference_calls == []
        assert run_count(session_id) == 0

        confirmation = proposal["confirmation"]

        assert confirmation["workflow"] == (
            "scope3_freight_estimation"
        )

        print("PASS: Live Scope 3 classification")

        print(
            "Planner latency:",
            proposal["plan"]["duration_ms"],
            "ms",
        )

        print("PASS: No freight inference before approval")

        token = confirmation["confirmation_token"]

        headers = {
            **FREIGHT_HEADERS,
            "X-Veridian-Confirmation": token,
        }

        response = client.post(
            url + "/execute",
            content=FREIGHT_RAW,
            headers=headers,
        )

        assert response.status_code == 201, response.text

        execution = response.json()
        result = execution["result"]

        assert execution["run_id"]
        assert execution["evidence_id"]

        assert result["scope"] == 3
        assert result["workflow"] == "scope3_freight_estimation"
        assert result["emissions_type"] == "model_estimated"

        estimated = Decimal(result["estimated_tco2e"])
        baseline = Decimal(result["baseline_tco2e"])

        assert estimated == pytest.approx(
            Decimal("2.3482604"),
            abs=Decimal("0.000001"),
        )

        assert baseline == Decimal("1.836")

        interval = result["prediction_interval"]

        lower = Decimal(interval["lower_tco2e"])
        upper = Decimal(interval["upper_tco2e"])

        assert 0 <= lower <= estimated <= upper

        assert result["inventory_updated"] is False
        assert result["independent_assurance"] == "not_granted"

        assert hashlib.sha256(
            FREIGHT_RAW
        ).hexdigest() in response.text

        assert inference_calls == ["inference"]
        assert run_count(session_id) == 1

        print("PASS: Authorized Random Forest inference")
        print("Estimated emissions:", estimated, "tCO2e")
        print("Baseline emissions:", baseline, "tCO2e")
        print("Prediction interval:", lower, upper, "tCO2e")
        print("PASS: Evidence integrity")
        print("PASS: Assurance boundaries")

        history = client.get(url)

        assert history.status_code == 200
        assert token not in history.text
        assert "synthetic training data" in history.text

        runs = history.json()["runs"]

        assert len(runs) == 1
        assert runs[0]["workflow"] == "scope3_freight_estimation"

        replay = client.post(
            url + "/execute",
            content=FREIGHT_RAW,
            headers=headers,
        )

        assert replay.status_code == 409
        assert inference_calls == ["inference"]
        assert run_count(session_id) == 1

        print("PASS: Replay rejected without additional inference")

        logout = client.post(
            "/api/auth/logout",
            headers={"Origin": "http://testserver"},
        )

        assert logout.status_code == 200
        assert client.get(url).status_code == 401

        print("PASS: Login revoked")
        print("SUCCESS: Live Scope 3 estimation completed")


@pytest.mark.skipif(
    os.environ.get("VERIDIAN_LIVE_AI") != "1",
    reason="Live AI integration requires explicit opt-in",
)
def test_live_ai_scope3_estimation(account_factory, monkeypatch):
    import hashlib

    from app.services.intelligence import scope3_adapter

    from tests.integration.test_intelligence_http import (
        FREIGHT_RAW,
        FREIGHT_HEADERS,
    )

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"

    original = scope3_adapter.fm.estimate
    inference_calls = []

    def tracked_estimate(*args, **kwargs):
        inference_calls.append("inference")
        return original(*args, **kwargs)

    monkeypatch.setattr(
        scope3_adapter.fm,
        "estimate",
        tracked_estimate,
    )

    account = account_factory()

    with TestClient(app) as client:
        login(client, account)

        session_id = create_session(client)
        url = f"{BASE}/{session_id}"

        response = client.post(
            url + "/plan",
            content=FREIGHT_RAW,
            headers=FREIGHT_HEADERS,
        )

        assert response.status_code == 200, response.text

        proposal = response.json()

        assert proposal["plan"]["model"] == "qwen3.5:4b"

        assert proposal["plan"]["intent"] == (
            "estimate_scope3_emissions"
        )

        assert proposal["plan"]["advisory"] is True
        assert proposal["execution_authorized"] is False
        assert proposal["decision"] == "confirmation_required"

        assert inference_calls == []
        assert run_count(session_id) == 0

        confirmation = proposal["confirmation"]

        assert confirmation["workflow"] == (
            "scope3_freight_estimation"
        )

        print("PASS: Live Scope 3 classification")

        print(
            "Planner latency:",
            proposal["plan"]["duration_ms"],
            "ms",
        )

        print("PASS: No freight inference before approval")

        token = confirmation["confirmation_token"]

        headers = {
            **FREIGHT_HEADERS,
            "X-Veridian-Confirmation": token,
        }

        response = client.post(
            url + "/execute",
            content=FREIGHT_RAW,
            headers=headers,
        )

        assert response.status_code == 201, response.text

        execution = response.json()
        result = execution["result"]

        assert execution["run_id"]
        assert execution["evidence_id"]

        assert result["scope"] == 3
        assert result["workflow"] == "scope3_freight_estimation"
        assert result["emissions_type"] == "model_estimated"

        estimated = Decimal(result["estimated_tco2e"])
        baseline = Decimal(result["baseline_tco2e"])

        assert estimated == pytest.approx(
            Decimal("2.3482604"),
            abs=Decimal("0.000001"),
        )

        assert baseline == Decimal("1.836")

        interval = result["prediction_interval"]

        lower = Decimal(interval["lower_tco2e"])
        upper = Decimal(interval["upper_tco2e"])

        assert 0 <= lower <= estimated <= upper

        assert result["inventory_updated"] is False
        assert result["independent_assurance"] == "not_granted"

        assert hashlib.sha256(
            FREIGHT_RAW
        ).hexdigest() in response.text

        assert inference_calls == ["inference"]
        assert run_count(session_id) == 1

        print("PASS: Authorized Random Forest inference")
        print("Estimated emissions:", estimated, "tCO2e")
        print("Baseline emissions:", baseline, "tCO2e")
        print("Prediction interval:", lower, upper, "tCO2e")
        print("PASS: Evidence integrity")
        print("PASS: Assurance boundaries")

        history = client.get(url)

        assert history.status_code == 200
        assert token not in history.text
        assert "synthetic training data" in history.text

        runs = history.json()["runs"]

        assert len(runs) == 1
        assert runs[0]["workflow"] == "scope3_freight_estimation"

        replay = client.post(
            url + "/execute",
            content=FREIGHT_RAW,
            headers=headers,
        )

        assert replay.status_code == 409
        assert inference_calls == ["inference"]
        assert run_count(session_id) == 1

        print("PASS: Replay rejected without additional inference")

        logout = client.post(
            "/api/auth/logout",
            headers={"Origin": "http://testserver"},
        )

        assert logout.status_code == 200
        assert client.get(url).status_code == 401

        print("PASS: Login revoked")
        print("SUCCESS: Live Scope 3 estimation completed")
