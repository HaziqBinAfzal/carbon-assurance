"""Authenticated intelligence HTTP lifecycle tests."""

import secrets
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import connect
from app.core.security import hash_password

from app.services.intelligence import orchestration


BASE = "/api/intelligence/sessions"

RAW = (
    b"facility,period,activity_type,quantity,unit,"
    b"factor_kg_co2e_per_unit,reported_tco2e\n"
    b"Site A,2026-03,electricity,10000,kWh,0.40,3.00\n"
)

INSTRUCTION = "Verify our purchased electricity emissions"

HEADERS = {
    "Content-Type": "text/csv",
    "X-Veridian-Instruction": INSTRUCTION,
    "X-Veridian-Filename": "electricity.csv",
    "Origin": "http://testserver",
}


@pytest.fixture(scope="module", autouse=True)
def database_guard():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"


@pytest.fixture
def account_factory():
    def create(role="sustainability"):
        identity = f"HTTP-TEST-{uuid4()}"
        password = secrets.token_urlsafe(32)

        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO users (
                        id, username, display_name,
                        password_hash, role, active
                    )
                    VALUES (%s, %s, %s, %s, %s, TRUE)
                """, (
                    identity,
                    identity.lower(),
                    "HTTP integration test",
                    hash_password(password),
                    role,
                ))

        return {
            "id": identity,
            "username": identity.lower(),
            "password": password,
        }

    return create


def login(client, account):
    response = client.post(
        "/api/auth/login",
        json={
            "username": account["username"],
            "password": account["password"],
        },
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 200, response.text
    assert client.cookies.get("carbon_session")

    cookie = response.headers.get("set-cookie", "").lower()

    assert "httponly" in cookie
    assert "samesite=strict" in cookie

    return response


def create_session(client):
    response = client.post(
        BASE,
        json={"title": "HTTP verification test"},
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 201, response.text

    return str(response.json()["id"])


def run_count(session_id):
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*)
                FROM intelligence_runs
                WHERE session_id = %s
            """, (session_id,))

            return cur.fetchone()[0]


@pytest.fixture
def context(account_factory, monkeypatch):
    calls = []

    def planner(instruction):
        calls.append(instruction)

        return {
            "model": "qwen3.5:4b",
            "intent": "verify_scope2_electricity",
            "duration_ms": 0,
            "advisory": True,
            "execution_authorized": False,
        }

    monkeypatch.setattr(
        orchestration,
        "classify_instruction",
        planner,
    )

    account = account_factory()

    client = TestClient(app)
    login(client, account)

    session_id = create_session(client)

    yield {
        "client": client,
        "account": account,
        "session_id": session_id,
        "url": f"{BASE}/{session_id}",
        "calls": calls,
    }

    client.close()


def plan(context, raw=RAW, headers=None):
    return context["client"].post(
        context["url"] + "/plan",
        content=raw,
        headers=HEADERS if headers is None else headers,
    )


def proposal(context):
    response = plan(context)

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["decision"] == "confirmation_required"
    assert data["execution_authorized"] is False

    assert run_count(context["session_id"]) == 0

    return data["confirmation"]["confirmation_token"]


def execute(context, token, raw=RAW, **overrides):
    headers = {
        **HEADERS,
        "X-Veridian-Confirmation": token,
        **overrides,
    }

    return context["client"].post(
        context["url"] + "/execute",
        content=raw,
        headers=headers,
    )


def test_complete_lifecycle(context):
    token = proposal(context)

    response = execute(context, token)

    assert response.status_code == 201, response.text

    result = response.json()

    assert result["run_id"]
    assert run_count(context["session_id"]) == 1

    history = context["client"].get(context["url"])

    assert history.status_code == 200
    assert "no-store" in history.headers.get(
        "cache-control", ""
    )

    assert token not in history.text


def test_anonymous_planning_rejected(context):
    with TestClient(app) as client:
        response = client.post(
            context["url"] + "/plan",
            content=RAW,
            headers=HEADERS,
        )

    assert response.status_code == 401
    assert context["calls"] == []


def test_auditor_cannot_plan(context, account_factory):
    with TestClient(app) as client:
        login(client, account_factory("auditor"))

        response = client.post(
            context["url"] + "/plan",
            content=RAW,
            headers=HEADERS,
        )

    assert response.status_code == 403
    assert context["calls"] == []


def test_cross_account_planning_rejected(
    context, account_factory
):
    with TestClient(app) as client:
        login(client, account_factory())

        response = client.post(
            context["url"] + "/plan",
            content=RAW,
            headers=HEADERS,
        )

    assert response.status_code == 404
    assert context["calls"] == []


def test_missing_confirmation_rejected(context):
    response = context["client"].post(
        context["url"] + "/execute",
        content=RAW,
        headers=HEADERS,
    )

    assert response.status_code == 422
    assert run_count(context["session_id"]) == 0


def test_replay_rejected(context):
    token = proposal(context)

    assert execute(context, token).status_code == 201
    assert execute(context, token).status_code == 409

    assert run_count(context["session_id"]) == 1


def test_modified_evidence_rejected(context):
    token = proposal(context)

    response = execute(
        context,
        token,
        raw=RAW.replace(b"10000", b"20000"),
    )

    assert response.status_code == 409
    assert run_count(context["session_id"]) == 0


def test_legacy_bypass_disabled(context):
    response = context["client"].post(
        context["url"] + "/verify",
        content=RAW,
        headers=HEADERS,
    )

    assert response.status_code == 410
    assert run_count(context["session_id"]) == 0


def test_logout_revokes_confirmation(context):
    token = proposal(context)

    client = context["client"]

    response = client.post(
        "/api/auth/logout",
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 200

    assert execute(context, token).status_code == 401

    login(client, context["account"])

    assert execute(context, token).status_code == 409
    assert run_count(context["session_id"]) == 0


def test_untrusted_origin_rejected(context):
    response = plan(
        context,
        headers={
            **HEADERS,
            "Origin": "https://untrusted.example",
        },
    )

    assert response.status_code == 403
    assert context["calls"] == []


def test_oversized_evidence_rejected(context):
    response = plan(
        context,
        raw=b"x" * (1048576 + 1),
    )

    assert response.status_code == 413
    assert context["calls"] == []


def test_wrong_media_type_rejected(context):
    response = plan(
        context,
        headers={
            **HEADERS,
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 415
    assert context["calls"] == []


def test_compressed_evidence_rejected(context):
    response = plan(
        context,
        headers={
            **HEADERS,
            "Content-Encoding": "gzip",
        },
    )

    assert response.status_code == 415
    assert context["calls"] == []


def test_missing_evidence_requires_upload(context):
    response = plan(context, raw=b"")

    assert response.status_code == 200

    data = response.json()

    assert data["decision"] == "evidence_required"
    assert "confirmation" not in data
    assert run_count(context["session_id"]) == 0


def test_confirmation_response_not_cached(context):
    response = plan(context)

    assert response.status_code == 200

    assert "no-store" in response.headers.get(
        "cache-control", ""
    )


def test_invalid_evidence_rejected(context):
    response = plan(context, raw=b"invalid CSV")

    assert response.status_code == 422
    assert run_count(context["session_id"]) == 0


GAS_RAW = (
    b"facility,period,activity_type,quantity,unit,"
    b"factor_kg_co2e_per_unit,reported_tco2e\n"
    b"Site A,2026-03,natural_gas,5000,kWh,0.20,0.80\n"
)

GAS_HEADERS = {
    **HEADERS,
    "X-Veridian-Instruction": (
        "Verify direct natural gas combustion emissions"
    ),
    "X-Veridian-Filename": "natural-gas.csv",
}


@pytest.fixture
def gas_context(context, monkeypatch):
    def planner(instruction):
        context["calls"].append(instruction)

        return {
            "model": "qwen3.5:4b",
            "intent": "verify_scope1_emissions",
            "duration_ms": 0,
            "advisory": True,
            "execution_authorized": False,
        }

    monkeypatch.setattr(
        orchestration,
        "classify_instruction",
        planner,
    )

    return context


def gas_proposal(context):
    response = plan(
        context,
        raw=GAS_RAW,
        headers=GAS_HEADERS,
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["decision"] == "confirmation_required"
    assert data["execution_authorized"] is False

    confirmation = data["confirmation"]

    assert confirmation["workflow"] == (
        "scope1_natural_gas_verification"
    )

    assert run_count(context["session_id"]) == 0

    return confirmation["confirmation_token"]


def gas_execute(context, token, raw=GAS_RAW):
    return execute(
        context,
        token,
        raw=raw,
        **GAS_HEADERS,
    )


def test_scope1_complete_lifecycle(gas_context):
    from decimal import Decimal

    token = gas_proposal(gas_context)

    response = gas_execute(gas_context, token)

    assert response.status_code == 201, response.text

    data = response.json()
    result = data["result"]

    assert result["scope"] == 1

    assert result["workflow"] == (
        "scope1_natural_gas_verification"
    )

    assert Decimal(result["calculated_tco2e"]) == 1
    assert Decimal(result["reported_tco2e"]) == Decimal("0.8")
    assert Decimal(result["difference_tco2e"]) == Decimal("0.2")

    assert result["finding"] == "understatement"
    assert result["organizational_boundary_verified"] is False
    assert result["independent_assurance"] == "not_granted"

    assert run_count(gas_context["session_id"]) == 1

    history = gas_context["client"].get(
        gas_context["url"]
    )

    assert history.status_code == 200

    runs = history.json()["runs"]

    assert len(runs) == 1

    assert runs[0]["workflow"] == (
        "scope1_natural_gas_verification"
    )

    assert token not in history.text


def test_scope1_replay_rejected(gas_context):
    token = gas_proposal(gas_context)

    assert gas_execute(gas_context, token).status_code == 201
    assert gas_execute(gas_context, token).status_code == 409

    assert run_count(gas_context["session_id"]) == 1


def test_scope1_modified_evidence_rejected(gas_context):
    token = gas_proposal(gas_context)

    response = gas_execute(
        gas_context,
        token,
        raw=GAS_RAW.replace(b"5000", b"9000"),
    )

    assert response.status_code == 409
    assert run_count(gas_context["session_id"]) == 0


def test_scope1_rejects_electricity_evidence(gas_context):
    response = plan(
        gas_context,
        raw=RAW,
        headers=GAS_HEADERS,
    )

    assert response.status_code == 422
    assert run_count(gas_context["session_id"]) == 0


def test_scope2_rejects_gas_evidence(context):
    response = plan(
        context,
        raw=GAS_RAW,
        headers=HEADERS,
    )

    assert response.status_code == 422
    assert run_count(context["session_id"]) == 0


def test_scope1_confirmation_cannot_execute_scope2(gas_context):
    token = gas_proposal(gas_context)

    response = execute(
        gas_context,
        token,
        raw=RAW,
    )

    assert response.status_code == 409
    assert run_count(gas_context["session_id"]) == 0


def test_scope1_logout_revocation(gas_context):
    token = gas_proposal(gas_context)

    client = gas_context["client"]

    response = client.post(
        "/api/auth/logout",
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 200

    assert gas_execute(gas_context, token).status_code == 401

    login(client, gas_context["account"])

    assert gas_execute(gas_context, token).status_code == 409

    assert run_count(gas_context["session_id"]) == 0


FREIGHT_RAW = (
    b"facility,period,shipment_id,distance_km,"
    b"cargo_tonnes,load_utilization,transport_mode\n"
    b"Site A,2026-03,FREIGHT-001,850,18,0.72,road\n"
)

FREIGHT_HEADERS = {
    **HEADERS,
    "X-Veridian-Instruction": (
        "Estimate Scope 3 freight transportation emissions"
    ),
    "X-Veridian-Filename": "freight.csv",
}


@pytest.fixture
def freight_context(context, monkeypatch):
    def planner(instruction):
        context["calls"].append(instruction)

        return {
            "model": "qwen3.5:4b",
            "intent": "estimate_scope3_emissions",
            "duration_ms": 0,
            "advisory": True,
            "execution_authorized": False,
        }

    monkeypatch.setattr(
        orchestration,
        "classify_instruction",
        planner,
    )

    return context


def freight_proposal(context):
    response = plan(
        context,
        raw=FREIGHT_RAW,
        headers=FREIGHT_HEADERS,
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["decision"] == "confirmation_required"
    assert data["execution_authorized"] is False

    confirmation = data["confirmation"]

    assert confirmation["workflow"] == (
        "scope3_freight_estimation"
    )

    assert run_count(context["session_id"]) == 0

    return confirmation["confirmation_token"]


def freight_execute(context, token, raw=FREIGHT_RAW):
    return execute(
        context,
        token,
        raw=raw,
        **FREIGHT_HEADERS,
    )


def test_scope3_complete_lifecycle(freight_context):
    import hashlib
    from decimal import Decimal

    token = freight_proposal(freight_context)

    response = freight_execute(freight_context, token)

    assert response.status_code == 201, response.text

    result = response.json()["result"]

    assert result["scope"] == 3
    assert result["workflow"] == "scope3_freight_estimation"
    assert result["emissions_type"] == "model_estimated"

    assert Decimal(result["estimated_tco2e"]) == pytest.approx(
        Decimal("2.1012832"),
        abs=Decimal("0.000001"),
    )

    assert Decimal(result["baseline_tco2e"]) == Decimal("1.836")

    assert result["inventory_updated"] is False
    assert result["independent_assurance"] == "not_granted"

    assert hashlib.sha256(FREIGHT_RAW).hexdigest() in response.text

    assert run_count(freight_context["session_id"]) == 1

    history = freight_context["client"].get(
        freight_context["url"]
    )

    assert history.status_code == 200

    runs = history.json()["runs"]

    assert len(runs) == 1
    assert runs[0]["workflow"] == "scope3_freight_estimation"

    assert token not in history.text
    assert "synthetic training data" in history.text


def test_scope3_replay_rejected(freight_context):
    token = freight_proposal(freight_context)

    assert freight_execute(
        freight_context, token
    ).status_code == 201

    assert freight_execute(
        freight_context, token
    ).status_code == 409

    assert run_count(freight_context["session_id"]) == 1


def test_scope3_modified_evidence_rejected(freight_context):
    token = freight_proposal(freight_context)

    response = freight_execute(
        freight_context,
        token,
        raw=FREIGHT_RAW.replace(b"850", b"950"),
    )

    assert response.status_code == 409
    assert run_count(freight_context["session_id"]) == 0


@pytest.mark.parametrize("raw", [RAW, GAS_RAW])
def test_scope3_rejects_energy_evidence(freight_context, raw):
    response = plan(
        freight_context,
        raw=raw,
        headers=FREIGHT_HEADERS,
    )

    assert response.status_code == 422
    assert run_count(freight_context["session_id"]) == 0


def test_scope2_rejects_freight_evidence(context):
    response = plan(
        context,
        raw=FREIGHT_RAW,
        headers=HEADERS,
    )

    assert response.status_code == 422
    assert run_count(context["session_id"]) == 0


def test_scope1_rejects_freight_evidence(gas_context):
    response = plan(
        gas_context,
        raw=FREIGHT_RAW,
        headers=GAS_HEADERS,
    )

    assert response.status_code == 422
    assert run_count(gas_context["session_id"]) == 0


def test_scope3_confirmation_cannot_execute_scope2(freight_context):
    token = freight_proposal(freight_context)

    response = execute(
        freight_context,
        token,
        raw=RAW,
    )

    assert response.status_code == 409
    assert run_count(freight_context["session_id"]) == 0


def test_scope3_logout_revocation(freight_context):
    token = freight_proposal(freight_context)

    client = freight_context["client"]

    response = client.post(
        "/api/auth/logout",
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 200

    assert freight_execute(
        freight_context, token
    ).status_code == 401

    login(client, freight_context["account"])

    assert freight_execute(
        freight_context, token
    ).status_code == 409

    assert run_count(freight_context["session_id"]) == 0


def test_scope3_inference_requires_confirmation(
    freight_context,
    monkeypatch,
):
    from app.services.intelligence import scope3_adapter

    original = scope3_adapter.tfm.estimate
    calls = []

    def tracked_estimate(*args, **kwargs):
        calls.append("inference")
        return original(*args, **kwargs)

    monkeypatch.setattr(
        scope3_adapter.tfm,
        "estimate",
        tracked_estimate,
    )

    token = freight_proposal(freight_context)

    assert calls == []
    assert run_count(freight_context["session_id"]) == 0

    rejected = freight_execute(
        freight_context,
        token,
        raw=FREIGHT_RAW.replace(b"850", b"950"),
    )

    assert rejected.status_code == 409
    assert calls == []

    approved = freight_execute(freight_context, token)

    assert approved.status_code == 201, approved.text
    assert calls == ["inference"]

    replay = freight_execute(freight_context, token)

    assert replay.status_code == 409
    assert calls == ["inference"]

    assert run_count(freight_context["session_id"]) == 1


def test_scope3_training_not_triggered_by_planning(
    freight_context,
    monkeypatch,
):
    from app.services.intelligence import scope3_adapter

    def forbidden(*args, **kwargs):
        pytest.fail("Model training triggered before approval")

    monkeypatch.setattr(
        scope3_adapter.tfm,
        "train_model",
        forbidden,
    )

    freight_proposal(freight_context)

    assert run_count(freight_context["session_id"]) == 0
