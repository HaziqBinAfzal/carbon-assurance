from copy import deepcopy

import pytest

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from app.services.audit.evidence import evidence_digest

from app.services.audit.signatures import (
    create_package,
    key_identifier,
    public_key_pem,
)

from app.services.intelligence import assurance_workflow as aw

from app.services.intelligence.planner import Intent

from app.services.intelligence.workflow_registry import (
    resolve_workflow,
    validate_workflow,
    execute_workflow,
)

PERIOD = "2026-11"
SNAPSHOT = "EVD-" + "a" * 64

RAW = (
    f"period_id,snapshot_id\n{PERIOD},{SNAPSHOT}\n"
).encode()


@pytest.fixture
def signed_package(monkeypatch, tmp_path):
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    evidence = {
        "period": {"id": PERIOD},
        "emissions": {"scope2_tco2e": "4.00"},
    }

    snapshot = {
        "id": SNAPSHOT,
        "period_id": PERIOD,
        "evidence": evidence,
        "content_sha256": evidence_digest(evidence),
    }

    package = create_package(
        snapshot, "TEST-SIGNER", private_key
    )

    path = tmp_path / "public.pem"
    path.write_bytes(public_key_pem(public_key))

    monkeypatch.setattr(aw, "PUBLIC_KEY_PATH", path)

    monkeypatch.setenv(
        "VERIDIAN_ASSURANCE_KEY_ID",
        key_identifier(public_key),
    )

    monkeypatch.setattr(
        aw,
        "get_signed_package",
        lambda period, snapshot: deepcopy(package),
    )

    return package


def test_workflow_registered():
    workflow = resolve_workflow(Intent.ASSURANCE)

    assert workflow.engine == "assurance"
    assert workflow.workflow_id == aw.WORKFLOW_ID


def test_validation_does_not_retrieve_evidence(monkeypatch):
    def forbidden(*args):
        pytest.fail("Evidence retrieved before approval")

    monkeypatch.setattr(
        aw, "get_signed_package", forbidden
    )

    monkeypatch.setattr(
        aw, "load_trusted_public_key", forbidden
    )

    result = validate_workflow(Intent.ASSURANCE, RAW)

    assert result["period_id"] == PERIOD
    assert result["snapshot_id"] == SNAPSHOT


@pytest.mark.parametrize("raw", [
    b"",
    b"\xff",
    b"period_id\n2026-11\n",
    b"period_id,snapshot_id\n2026-11,INVALID\n",
    b"period_id,snapshot_id\n../secret,INVALID\n",
    RAW + RAW,
    b"x" * 4097,
])
def test_invalid_requests_rejected(raw):
    with pytest.raises(ValueError):
        aw.validate_assurance_csv(raw)


def test_valid_signed_evidence(signed_package):
    result = execute_workflow(Intent.ASSURANCE, RAW)

    assert result["status"] == "integrity_verified"
    assert result["verification"]["verified"]
    assert result["eligible_for_integrity_checked_export"]
    assert result["independent_assurance"] == "not_granted"
    assert result["source_authenticity"] == "not_verified"
    assert result["regulatory_compliance"] == "not_determined"
    assert result["evidence_mutated"] is False
    assert result["signature_created"] is False
    assert len(result["execution_trace"]) == 4


def test_modified_evidence_rejected(signed_package):
    signed_package["snapshot"]["evidence"]["emissions"][
        "scope2_tco2e"
    ] = "999999"

    result = aw.execute_assurance_csv(RAW)

    assert result["status"] == "integrity_failed"
    assert not result["verification"]["hash_valid"]
    assert not result["eligible_for_integrity_checked_export"]


def test_recalculated_hash_rejected(signed_package):
    snapshot = signed_package["snapshot"]

    snapshot["evidence"]["emissions"][
        "scope2_tco2e"
    ] = "999999"

    snapshot["content_sha256"] = evidence_digest(
        snapshot["evidence"]
    )

    result = aw.execute_assurance_csv(RAW)

    assert result["verification"]["hash_valid"]
    assert not result["verification"]["signature_valid"]
    assert not result["verification"]["verified"]


def test_wrong_trusted_key(signed_package, monkeypatch):
    monkeypatch.setenv(
        "VERIDIAN_ASSURANCE_KEY_ID", "0" * 64
    )

    with pytest.raises(ValueError, match="fingerprint"):
        aw.execute_assurance_csv(RAW)


def test_missing_trust_configuration(
    signed_package, monkeypatch
):
    monkeypatch.delenv(
        "VERIDIAN_ASSURANCE_KEY_ID", raising=False
    )

    with pytest.raises(ValueError):
        aw.execute_assurance_csv(RAW)


def test_missing_package(monkeypatch):
    monkeypatch.setattr(
        aw, "get_signed_package", lambda *args: None
    )

    with pytest.raises(ValueError, match="not found"):
        aw.execute_assurance_csv(RAW)


def test_cross_period_reference(signed_package):
    signed_package["snapshot"]["period_id"] = "2026-10"

    with pytest.raises(ValueError, match="reference"):
        aw.execute_assurance_csv(RAW)


def test_summary_preserves_assurance_boundary(signed_package):
    result = aw.execute_assurance_csv(RAW)
    summary = aw.summarize_assurance(result)

    assert "has not been granted" in summary
    assert "Human review" in summary
