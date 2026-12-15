import pytest

from app.services.reporting.submission import transition


@pytest.mark.parametrize("status,action,role,expected", [
    ("PREPARED", "approve", "verifier", "APPROVED"),
    ("PREPARED", "cancel", "sustainability", "CANCELLED"),
    ("APPROVED", "cancel", "sustainability", "CANCELLED"),
    ("APPROVED", "simulate_submit", "sustainability",
     "SIMULATED_SUBMITTED"),
    ("SIMULATED_SUBMITTED", "acknowledge", "verifier",
     "SIMULATED_ACKNOWLEDGED"),
    ("SIMULATED_SUBMITTED", "reject", "verifier",
     "SIMULATED_REJECTED"),
])
def test_valid_transition(status, action, role, expected):
    result = transition(status, action, role, "user-b", "user-a")

    assert result["status"] == expected
    assert result["simulated"] is True
    assert result["external_submission"] is False
    assert result["regulatory_acceptance"] is False


@pytest.mark.parametrize("status,action,role", [
    ("PREPARED", "approve", "sustainability"),
    ("PREPARED", "approve", "auditor"),
    ("APPROVED", "simulate_submit", "verifier"),
    ("SIMULATED_SUBMITTED", "acknowledge", "sustainability"),
    ("SIMULATED_SUBMITTED", "reject", "auditor"),
])
def test_unauthorized_transition(status, action, role):
    with pytest.raises(PermissionError):
        transition(status, action, role, "user-b", "user-a")


@pytest.mark.parametrize("status,action", [
    ("PREPARED", "simulate_submit"),
    ("PREPARED", "acknowledge"),
    ("APPROVED", "approve"),
    ("SIMULATED_SUBMITTED", "simulate_submit"),
    ("SIMULATED_ACKNOWLEDGED", "reject"),
    ("SIMULATED_REJECTED", "simulate_submit"),
    ("CANCELLED", "approve"),
    ("UNKNOWN", "approve"),
    ("APPROVED", "submit_external"),
])
def test_invalid_transition(status, action):
    with pytest.raises(ValueError):
        transition(status, action, "verifier", "user-b", "user-a")


def test_self_approval_denied():
    with pytest.raises(PermissionError):
        transition(
            "PREPARED", "approve", "verifier",
            "same-user", "same-user",
        )
