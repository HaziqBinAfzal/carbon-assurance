import pytest

from app.services.intelligence.planner import Intent

from app.services.intelligence.execution_policy import (
    Decision,
    evaluate_plan,
)


def evaluate(intent=Intent.SCOPE2, **overrides):
    arguments = {
        "role": "sustainability",
        "session_owned": True,
        "evidence_present": True,
        "media_type": "text/csv",
    }

    arguments.update(overrides)

    return evaluate_plan(intent, **arguments)


@pytest.mark.parametrize(
    "role",
    ["auditor", "admin", "anonymous", "", None, []],
)
def test_unauthorized_roles(role):
    assert evaluate(role=role).decision is Decision.DENIED


@pytest.mark.parametrize(
    "owned",
    [False, None, 0, 1, "true"],
)
def test_session_ownership_required(owned):
    assert evaluate(
        session_owned=owned
    ).decision is Decision.DENIED


@pytest.mark.parametrize(
    "intent",
    ["verify_scope2_electricity", None, {}, [], 1],
)
def test_invalid_intents(intent):
    assert evaluate(intent).decision is Decision.DENIED


def test_unsupported_operation():
    assert evaluate(
        Intent.UNSUPPORTED
    ).decision is Decision.DENIED


def test_ambiguous_instruction():
    assert evaluate(
        Intent.CLARIFY
    ).decision is Decision.CLARIFICATION


@pytest.mark.parametrize(
    "intent",
    [
        Intent.COMPLIANCE,
        Intent.QUALITY,
    ],
)
def test_remaining_engines_require_confirmation(intent):
    result = evaluate(intent)
    assert result.decision is Decision.CONFIRMATION_REQUIRED
    assert result.workflow == intent.value


@pytest.mark.parametrize(
    "present",
    [False, None, 0, 1, "true"],
)
def test_evidence_required(present):
    assert evaluate(
        evidence_present=present
    ).decision is Decision.EVIDENCE_REQUIRED


@pytest.mark.parametrize(
    "media_type",
    [
        "application/pdf",
        "application/json",
        "text/plain",
        "application/octet-stream",
        None,
    ],
)
def test_invalid_evidence_type(media_type):
    assert evaluate(
        media_type=media_type
    ).decision is Decision.DENIED


@pytest.mark.parametrize(
    "role",
    ["sustainability", "verifier"],
)
def test_confirmation_required(role):
    result = evaluate(role=role)

    assert result.decision is Decision.CONFIRMATION_REQUIRED

    assert result.workflow == Intent.SCOPE2.value


def test_no_execution_authorization_state():
    assert "authorized" not in {
        decision.value for decision in Decision
    }


@pytest.mark.parametrize(
    "role",
    ["sustainability", "verifier"],
)
def test_scope1_confirmation_required(role):
    result = evaluate(Intent.SCOPE1, role=role)

    assert result.decision is Decision.CONFIRMATION_REQUIRED
    assert result.workflow == Intent.SCOPE1.value


def test_scope1_requires_evidence():
    assert evaluate(
        Intent.SCOPE1,
        evidence_present=False,
    ).decision is Decision.EVIDENCE_REQUIRED


def test_scope1_rejects_auditor():
    assert evaluate(
        Intent.SCOPE1,
        role="auditor",
    ).decision is Decision.DENIED


def test_scope1_requires_session_ownership():
    assert evaluate(
        Intent.SCOPE1,
        session_owned=False,
    ).decision is Decision.DENIED


def test_scope1_rejects_invalid_media_type():
    assert evaluate(
        Intent.SCOPE1,
        media_type="application/json",
    ).decision is Decision.DENIED


def test_scope3_requires_confirmation():
    result = evaluate(Intent.SCOPE3)

    assert result.decision is Decision.CONFIRMATION_REQUIRED
    assert result.workflow == "estimate_scope3_emissions"


@pytest.mark.parametrize("role", [
    "auditor",
    "anonymous",
    "administrator",
    None,
])
def test_scope3_unauthorized_roles_denied(role):
    result = evaluate_plan(
        Intent.SCOPE3,
        role=role,
        session_owned=True,
        evidence_present=True,
        media_type="text/csv",
    )

    assert result.decision is Decision.DENIED


def test_scope3_requires_session_ownership():
    result = evaluate_plan(
        Intent.SCOPE3,
        role="sustainability",
        session_owned=False,
        evidence_present=True,
        media_type="text/csv",
    )

    assert result.decision is Decision.DENIED


def test_scope3_requires_evidence():
    result = evaluate_plan(
        Intent.SCOPE3,
        role="sustainability",
        session_owned=True,
        evidence_present=False,
    )

    assert result.decision is Decision.EVIDENCE_REQUIRED


@pytest.mark.parametrize("media_type", [
    "application/json",
    "application/pdf",
    "application/octet-stream",
    None,
])
def test_scope3_rejects_invalid_media_type(media_type):
    result = evaluate_plan(
        Intent.SCOPE3,
        role="sustainability",
        session_owned=True,
        evidence_present=True,
        media_type=media_type,
    )

    assert result.decision is Decision.DENIED


def test_ledger_requires_confirmation():
    result = evaluate(Intent.LEDGER)

    assert result.decision is Decision.CONFIRMATION_REQUIRED
    assert result.workflow == "inspect_carbon_credits"


def test_ledger_auditor_cannot_execute():
    result = evaluate(
        Intent.LEDGER,
        role="auditor",
    )

    assert result.decision is Decision.DENIED


def test_ledger_requires_owned_session():
    result = evaluate(
        Intent.LEDGER,
        session_owned=False,
    )

    assert result.decision is Decision.DENIED


def test_ledger_requires_evidence():
    result = evaluate(
        Intent.LEDGER,
        evidence_present=False,
    )

    assert result.decision is Decision.EVIDENCE_REQUIRED


def test_ledger_rejects_wrong_media_type():
    result = evaluate(
        Intent.LEDGER,
        media_type="application/json",
    )

    assert result.decision is Decision.DENIED


def test_assurance_requires_confirmation():
    assert evaluate(
        Intent.ASSURANCE
    ).decision is Decision.CONFIRMATION_REQUIRED
