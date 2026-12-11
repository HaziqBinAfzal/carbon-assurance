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
        Intent.SCOPE1,
        Intent.SCOPE3,
        Intent.LEDGER,
        Intent.ASSURANCE,
        Intent.GREENWASHING,
        Intent.COMPLIANCE,
        Intent.QUALITY,
    ],
)
def test_unintegrated_workflows(intent):
    assert evaluate(
        intent
    ).decision is Decision.UNAVAILABLE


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
