from copy import deepcopy

import pytest

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from app.services.audit.evidence import (
    evidence_digest,
    collect_evidence,
)

from app.services.audit.signatures import (
    create_package,
    verify_package,
    sign_snapshot,
    get_signed_package,
)

from app.core.database import connect


@pytest.fixture
def signed_fixture():

    evidence = {
        "period": {"id": "TEST-PERIOD"},
        "emissions": {"scope2_tco2e": "500"},
    }

    snapshot = {
        "id": "TEST-SNAPSHOT",
        "period_id": "TEST-PERIOD",
        "content_sha256": evidence_digest(evidence),
        "evidence": evidence,
    }

    key = Ed25519PrivateKey.generate()

    package = create_package(
        snapshot,
        "TEST-SIGNER",
        key,
    )

    return package, key


def test_original_signature_valid(signed_fixture):

    package, key = signed_fixture

    assert verify_package(
        package, key.public_key()
    )["verified"]


def test_modified_emissions_detected(signed_fixture):

    package, key = signed_fixture

    package["snapshot"]["evidence"]["emissions"][
        "scope2_tco2e"
    ] = "400"

    result = verify_package(package, key.public_key())

    assert not result["hash_valid"]
    assert not result["verified"]


def test_recalculated_hash_cannot_forge_signature(signed_fixture):

    package, key = signed_fixture

    snapshot = package["snapshot"]

    snapshot["evidence"]["emissions"][
        "scope2_tco2e"
    ] = "400"

    snapshot["content_sha256"] = evidence_digest(
        snapshot["evidence"]
    )

    result = verify_package(package, key.public_key())

    assert result["hash_valid"]
    assert not result["signature_valid"]
    assert not result["verified"]


def test_modified_signature_detected(signed_fixture):

    package, key = signed_fixture

    package["signature"]["signature"] = "AAAA"

    assert not verify_package(
        package, key.public_key()
    )["verified"]


def test_wrong_public_key_rejected(signed_fixture):

    package, _ = signed_fixture

    different_key = Ed25519PrivateKey.generate()

    result = verify_package(
        package,
        different_key.public_key(),
    )

    assert not result["trusted_key_valid"]
    assert not result["verified"]


def test_signer_identity_tampering(signed_fixture):

    package, key = signed_fixture

    package["signature"]["signed_by"] = "FORGED-SIGNER"

    assert not verify_package(
        package, key.public_key()
    )["verified"]


def test_period_tampering(signed_fixture):

    package, key = signed_fixture

    package["snapshot"]["period_id"] = "OTHER-PERIOD"

    assert not verify_package(
        package, key.public_key()
    )["verified"]


def test_invalid_snapshot_cannot_be_signed(signed_fixture):

    package, key = signed_fixture

    snapshot = deepcopy(package["snapshot"])

    snapshot["content_sha256"] = "0" * 64

    with pytest.raises(ValueError):
        create_package(snapshot, "TEST-SIGNER", key)


def test_persistent_signature():

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT id
                FROM reporting_periods
                WHERE start_date = '2026-11-01'
                ORDER BY id
                LIMIT 1
            """)

            period = cur.fetchone()[0]

    snapshot = collect_evidence(
        period,
        "USER-SUSTAINABILITY",
    )["snapshot"]

    first = sign_snapshot(
        period,
        snapshot["id"],
        "USER-SUSTAINABILITY",
    )

    second = sign_snapshot(
        period,
        snapshot["id"],
        "USER-SUSTAINABILITY",
    )

    assert first["verification"]["verified"]
    assert second["verification"]["verified"]

    assert first["package"]["signature"] == (
        second["package"]["signature"]
    )

    assert get_signed_package(
        period, snapshot["id"]
    ) is not None

    assert first["independently_assured"] is False
