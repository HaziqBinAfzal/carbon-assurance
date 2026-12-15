import pytest

from app.services.intelligence import orchestration
from app.services.intelligence.workflow_registry import WORKFLOWS


@pytest.fixture
def isolated(monkeypatch):
    monkeypatch.setattr(
        orchestration, "authorize_context",
        lambda *args: "sustainability"
    )

    def reject_ai(*args):
        pytest.fail("Qwen must not be called")

    monkeypatch.setattr(
        orchestration, "classify_instruction", reject_ai
    )

    monkeypatch.setattr(
        orchestration, "issue_confirmation",
        lambda *args, **kwargs: {
            "workflow": WORKFLOWS[args[2]].workflow_id
        }
    )


@pytest.mark.parametrize("workflow", list(WORKFLOWS.values()))
def test_direct_selection(isolated, workflow):
    result = orchestration.prepare_verification(
        "test-owner", "test-session", "test-login",
        "Verify evidence", "evidence.csv", b"test",
        workflow_id=workflow.workflow_id,
    )

    assert result["plan"]["model"] == "deterministic"
    assert result["decision"] == "confirmation_required"
    assert result["execution_authorized"] is False
    assert result["confirmation"]["workflow"] == workflow.workflow_id


def test_unknown_workflow(isolated):
    with pytest.raises(ValueError):
        orchestration.prepare_verification(
            "test-owner", "test-session", "test-login",
            "Verify evidence", "evidence.csv", b"test",
            workflow_id="unknown",
        )


def test_unauthorized_role(isolated, monkeypatch):
    monkeypatch.setattr(
        orchestration, "authorize_context",
        lambda *args: "auditor"
    )

    workflow = next(iter(WORKFLOWS.values()))

    result = orchestration.prepare_verification(
        "test-owner", "test-session", "test-login",
        "Verify evidence", "evidence.csv", b"test",
        workflow_id=workflow.workflow_id,
    )

    assert result["decision"] == "denied"
    assert "confirmation" not in result
