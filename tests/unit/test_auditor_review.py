from copy import deepcopy

import pytest

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from app.services.audit.evidence import evidence_digest
from app.services.audit.signatures import create_package
from app.services.audit.review import (
    inspect_package,
    authorize_decision,
    validate_decision,
)


@pytest.fixture
def signed():
    key = Ed25519PrivateKey.generate()
    evidence = {
        "period": {"id": "PERIOD-1"},
        "activity_records": [{"quantity": 100}],
    }
    snapshot = {
        "id": "EVD-test",
        "period_id": "PERIOD-1",
        "collected_by": "collector",
        "evidence": evidence,
        "content_sha256": evidence_digest(evidence),
    }
    return create_package(
        snapshot, "signer", key
    ), key.public_key()


def test_valid_review(signed):
    package, key = signed
    assert authorize_decision(
        package, key,
        {"id": "reviewer", "role": "auditor"},
        package["snapshot"]["content_sha256"],
    )


@pytest.mark.parametrize("identity", ["collector", "signer"])
def test_self_review_denied(signed, identity):
    package, key = signed
    with pytest.raises(PermissionError):
        authorize_decision(
            package, key,
            {"id": identity, "role": "auditor"},
            package["snapshot"]["content_sha256"],
        )


def test_wrong_role_denied(signed):
    package, key = signed
    with pytest.raises(PermissionError):
        authorize_decision(
            package, key,
            {"id": "reviewer", "role": "verifier"},
            package["snapshot"]["content_sha256"],
        )


def test_tampered_evidence_denied(signed):
    package, key = signed
    package = deepcopy(package)
    package["snapshot"]["evidence"]["activity_records"][0][
        "quantity"
    ] = 999

    with pytest.raises(ValueError):
        authorize_decision(
            package, key,
            {"id": "reviewer", "role": "auditor"},
            package["snapshot"]["content_sha256"],
        )


def test_wrong_digest_denied(signed):
    package, key = signed
    with pytest.raises(ValueError):
        authorize_decision(
            package, key,
            {"id": "reviewer", "role": "auditor"},
            "0" * 64,
        )


def test_untrusted_key_denied(signed):
    package, _ = signed
    key = Ed25519PrivateKey.generate().public_key()

    with pytest.raises(ValueError):
        authorize_decision(
            package, key,
            {"id": "reviewer", "role": "auditor"},
            package["snapshot"]["content_sha256"],
        )


def test_assurance_boundary(signed):
    package, key = signed
    result = inspect_package(package, key)
    assert result["verification"]["verified"]
    assert result["independent_assurance"] == "NOT_GRANTED"
    assert result["legal_compliance"] == "NOT_DETERMINED"


def test_valid_rationale():
    assert validate_decision(
        "REVIEWED",
        "  Evidence inspected by assigned reviewer.  ",
        "a" * 64,
    ) == "Evidence inspected by assigned reviewer."


@pytest.mark.parametrize("decision,note,digest", [
    ("APPROVED", "Valid length review rationale", "a" * 64),
    ("REVIEWED", "short", "a" * 64),
    ("REVIEWED", "Valid length review rationale", "bad"),
])
def test_invalid_decisions(decision, note, digest):
    with pytest.raises(ValueError):
        validate_decision(decision, note, digest)
