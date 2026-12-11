import hashlib

import pytest

from app.services.intelligence import ledger_adapter as ledger


def credit(**changes):
    record = {
        "id": "CARBON-TEST-001",
        "projectId": "SOLAR-TEST-001",
        "originRegistry": "Org1MSP",
        "ownerMSP": "Org1MSP",
        "quantityKgCO2e": 1000,
        "vintage": 2026,
        "evidenceHash": "a" * 64,
        "status": "ACTIVE",
        "issuedAt": "2026-12-01T10:00:00Z",
        "updatedAt": "2026-12-01T10:00:00Z",
        "retiredAt": "",
        "retirementReason": "",
        "transactionId": "b" * 64,
        "verificationPolicyId": "",
        "verificationTxId": "",
        "verifierMSP": "",
        "simulated": True,
    }

    record.update(changes)
    return record


def entry(record):
    return {
        "transactionId": record["transactionId"],
        "timestamp": record["updatedAt"],
        "deleted": False,
        "credit": record,
    }


@pytest.mark.parametrize("value", [
    "",
    "../credits",
    "CARBON/001",
    "CARBON?001",
    "CARBON%2F001",
    "carbon-001",
    "A" * 81,
    None,
])
def test_invalid_credit_id(value):
    with pytest.raises(ledger.LedgerAssessmentError):
        ledger.validate_credit_id(value)


@pytest.mark.parametrize("changes", [
    {"quantityKgCO2e": -1},
    {"quantityKgCO2e": True},
    {"quantityKgCO2e": 0},
    {"quantityKgCO2e": 1000000001},
    {"ownerMSP": "UnknownMSP"},
    {"originRegistry": "UnknownMSP"},
    {"vintage": 1999},
    {"vintage": True},
    {"evidenceHash": "invalid"},
    {"transactionId": "invalid"},
    {"status": "UNKNOWN"},
    {"simulated": False},
    {"status": "RETIRED"},
    {"retiredAt": "unexpected"},
])
def test_invalid_credit_record(changes):
    with pytest.raises(ledger.LedgerAssessmentError):
        ledger.validate_credit(
            credit(**changes),
            "CARBON-TEST-001",
        )


def test_peer_agreement(monkeypatch):
    monkeypatch.setattr(
        ledger,
        "gateway_get",
        lambda path, registry: credit(),
    )

    result = ledger.read_consistent("/test", dict)

    assert result == credit()


def test_peer_disagreement(monkeypatch):
    def gateway(path, registry):
        return credit(
            quantityKgCO2e=(
                1000 if registry == "org1" else 2000
            )
        )

    monkeypatch.setattr(ledger, "gateway_get", gateway)

    with pytest.raises(
        ledger.LedgerAssessmentError,
        match="disagree",
    ):
        ledger.read_consistent("/test", dict)


def test_complete_lifecycle():
    issued = credit()

    transferred = credit(
        ownerMSP="Org2MSP",
        transactionId="c" * 64,
        updatedAt="2026-12-01T11:00:00Z",
    )

    retired = {
        **transferred,
        "status": "RETIRED",
        "transactionId": "d" * 64,
        "updatedAt": "2026-12-01T12:00:00Z",
        "retiredAt": "2026-12-01T12:00:00Z",
        "retirementReason": "Test retirement",
    }

    result = ledger.inspect_history(
        [
            entry(retired),
            entry(transferred),
            entry(issued),
        ],
        retired,
    )

    assert [event["operation"] for event in result] == [
        "ISSUANCE",
        "TRANSFER",
        "RETIREMENT",
    ]


def test_quantity_change_rejected():
    issued = credit()

    modified = credit(
        ownerMSP="Org2MSP",
        quantityKgCO2e=2000,
        transactionId="c" * 64,
    )

    with pytest.raises(ledger.LedgerAssessmentError):
        ledger.inspect_history(
            [entry(modified), entry(issued)],
            modified,
        )


def test_reactivation_rejected():
    issued = credit()

    retired = credit(
        status="RETIRED",
        retiredAt="2026-12-01T11:00:00Z",
        retirementReason="Test retirement",
        transactionId="c" * 64,
    )

    reactivated = credit(
        ownerMSP="Org2MSP",
        transactionId="d" * 64,
    )

    with pytest.raises(
        ledger.LedgerAssessmentError,
        match="after retirement",
    ):
        ledger.inspect_history(
            [
                entry(reactivated),
                entry(retired),
                entry(issued),
            ],
            reactivated,
        )


def test_duplicate_transaction_rejected():
    record = credit()

    with pytest.raises(ledger.LedgerAssessmentError):
        ledger.inspect_history(
            [entry(record), entry(record)],
            record,
        )


def test_deleted_history_rejected():
    record = credit()
    deleted = {**entry(record), "deleted": True}

    with pytest.raises(ledger.LedgerAssessmentError):
        ledger.inspect_history([deleted], record)


def test_current_state_mismatch():
    record = credit()

    current = credit(
        ownerMSP="Org2MSP",
        transactionId="c" * 64,
    )

    with pytest.raises(ledger.LedgerAssessmentError):
        ledger.inspect_history([entry(record)], current)


def test_origin_validation():
    record = credit()

    expected = hashlib.sha256(
        b"CARBON-ORIGIN-V1|SOLAR-TEST-001|2026"
    ).hexdigest()

    origin = {
        "originId": expected,
        "projectId": record["projectId"],
        "vintage": record["vintage"],
        "issuerMSP": record["originRegistry"],
        "evidenceHash": record["evidenceHash"],
        "simulated": True,
    }

    assert ledger.inspect_origin(origin, record) == expected

    origin["evidenceHash"] = "f" * 64

    with pytest.raises(ledger.LedgerAssessmentError):
        ledger.inspect_origin(origin, record)


def test_read_only_inspection(monkeypatch):
    record = credit()
    calls = []

    origin = {
        "originId": hashlib.sha256(
            b"CARBON-ORIGIN-V1|SOLAR-TEST-001|2026"
        ).hexdigest(),
        "projectId": record["projectId"],
        "vintage": record["vintage"],
        "issuerMSP": record["originRegistry"],
        "evidenceHash": record["evidenceHash"],
        "simulated": True,
    }

    def gateway(path, registry):
        calls.append((path, registry))

        if path.endswith("/history"):
            return [entry(record)]

        if path.startswith("/v1/origins/"):
            return origin

        assert path == "/v1/credits/CARBON-TEST-001"
        return record

    monkeypatch.setattr(ledger, "gateway_get", gateway)

    result = ledger.inspect_carbon_credit(
        "CARBON-TEST-001"
    )

    assert len(calls) == 6
    assert result["ledger_mutated"] is False
    assert result["peer_consistency"] == "matched"
    assert result["lifecycle_integrity"] == "passed"
    assert result["origin_integrity"] == "passed"
    assert result["externally_certified"] is False
    assert result["external_double_counting"] == "not_determined"
    assert result["verification_status"] == "legacy_policy_missing"
