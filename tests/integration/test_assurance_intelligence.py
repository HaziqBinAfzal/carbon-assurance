import hashlib
import os
from copy import deepcopy
from uuid import uuid4

import pytest

from fastapi.testclient import TestClient

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from psycopg.types.json import Jsonb

from app.core.database import connect
from app.services.audit.evidence import evidence_digest
from app.main import app

from app.services.audit import signatures
from app.services.audit.evidence import collect_evidence

from app.services.intelligence import assurance_workflow

from tests.integration.test_intelligence_http import (
    account_factory,
    login,
    create_session,
    run_count,
)


@pytest.mark.skipif(
    os.environ.get("VERIDIAN_LIVE_AI") != "1",
    reason="Live AI verification is opt-in",
)
def test_authenticated_live_assurance(
    account_factory,
    monkeypatch,
    tmp_path,
):
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"

    period = "2026-11"

    original_snapshot = collect_evidence(
        period,
        "USER-SUSTAINABILITY",
    )["snapshot"]

    evidence = deepcopy(original_snapshot["evidence"])

    evidence["integration_test_fixture"] = {
        "id": uuid4().hex,
        "simulated": True,
        "purpose": "Authenticated assurance validation",
    }

    digest = evidence_digest(evidence)

    snapshot_id = "EVD-" + hashlib.sha256(
        f"{period}|{digest}".encode()
    ).hexdigest()

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"

            cur.execute("""
                INSERT INTO evidence_snapshots (
                    id,
                    period_id,
                    collected_by,
                    content_sha256,
                    evidence
                )
                VALUES (%s, %s, %s, %s, %s)
            """, (
                snapshot_id,
                period,
                "USER-SUSTAINABILITY",
                digest,
                Jsonb(evidence),
            ))

    snapshot = {"id": snapshot_id}

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    with monkeypatch.context() as patch:
        patch.setattr(
            signatures,
            "load_private_key",
            lambda key=private_key: key,
        )

        signatures.sign_snapshot(
            period,
            snapshot["id"],
            "USER-SUSTAINABILITY",
        )

    del private_key

    path = tmp_path / "public.pem"

    path.write_bytes(
        signatures.public_key_pem(public_key)
    )

    monkeypatch.setattr(
        assurance_workflow,
        "PUBLIC_KEY_PATH",
        path,
    )

    monkeypatch.setenv(
        "VERIDIAN_ASSURANCE_KEY_ID",
        signatures.key_identifier(public_key),
    )

    def forbidden_private_key():
        pytest.fail("Private key accessed during verification")

    monkeypatch.setattr(
        signatures,
        "load_private_key",
        forbidden_private_key,
    )

    raw = (
        "period_id,snapshot_id\n"
        f"{period},{snapshot['id']}\n"
    ).encode()

    headers = {
        "Content-Type": "text/csv",
        "X-Veridian-Instruction": (
            "Review the signed evidence snapshot "
            "and verify its cryptographic integrity"
        ),
        "X-Veridian-Filename": "assurance.csv",
        "Origin": "http://testserver",
    }

    calls = []

    original = assurance_workflow.get_signed_package

    def tracked_retrieval(period_id, snapshot_id):
        calls.append((period_id, snapshot_id))
        return original(period_id, snapshot_id)

    monkeypatch.setattr(
        assurance_workflow,
        "get_signed_package",
        tracked_retrieval,
    )

    with TestClient(app) as client:
        account = account_factory("sustainability")

        login(client, account)

        session_id = create_session(client)

        endpoint = (
            f"/api/intelligence/sessions/{session_id}"
        )

        proposal = client.post(
            f"{endpoint}/plan",
            content=raw,
            headers=headers,
        )

        assert proposal.status_code == 200, proposal.text

        plan = proposal.json()

        assert plan["plan"]["intent"] == "review_evidence"
        assert plan["decision"] == "confirmation_required"
        assert plan["execution_authorized"] is False
        assert calls == []

        print("PASS: Local AI selected assurance")
        print("PASS: No evidence retrieved before approval")

        token = plan["confirmation"]["confirmation_token"]

        approved_headers = {
            **headers,
            "X-Veridian-Confirmation": token,
        }

        response = client.post(
            f"{endpoint}/execute",
            content=raw,
            headers=approved_headers,
        )

        assert response.status_code == 201, response.text

        result = response.json()["result"]

        assert result["workflow"] == "evidence_assurance_review"
        assert result["status"] == "integrity_verified"
        assert result["verification"]["verified"] is True
        assert result["verification"]["hash_valid"] is True
        assert result["verification"]["signature_valid"] is True
        assert result["verification"]["trusted_key_valid"] is True

        assert result["request_sha256"] == (
            hashlib.sha256(raw).hexdigest()
        )

        assert result["independent_assurance"] == "not_granted"
        assert result["regulatory_compliance"] == "not_determined"
        assert result["evidence_mutated"] is False
        assert result["signature_created"] is False

        assert calls == [(period, snapshot["id"])]

        print("PASS: Actual database evidence verified")
        print("PASS: SHA-256 and Ed25519 verified")
        print("PASS: Trusted public key verified")
        print("PASS: Private key not accessed")
        print("PASS: Independent assurance boundary preserved")

        replay = client.post(
            f"{endpoint}/execute",
            content=raw,
            headers=approved_headers,
        )

        assert replay.status_code == 409
        assert len(calls) == 1

        history = client.get(endpoint)

        assert history.status_code == 200
        assert token not in history.text
        assert "integrity_verified" in history.text

        print("PASS: Replay rejected")
        print("PASS: Verification history persisted")
        print("PASS: Confirmation token protected")

        print(
            "Assurance execution:",
            result["duration_ms"],
            "ms",
        )
