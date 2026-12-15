"""Controlled regulatory submission lifecycle."""

TRANSITIONS = {
    "PREPARED": {
        "approve": ("APPROVED", "verifier"),
        "cancel": ("CANCELLED", "sustainability"),
    },
    "APPROVED": {
        "simulate_submit": ("SIMULATED_SUBMITTED", "sustainability"),
        "cancel": ("CANCELLED", "sustainability"),
    },
    "SIMULATED_SUBMITTED": {
        "acknowledge": ("SIMULATED_ACKNOWLEDGED", "verifier"),
        "reject": ("SIMULATED_REJECTED", "verifier"),
    },
}


def transition(status, action, role, actor, prepared_by):
    rule = TRANSITIONS.get(status, {}).get(action)

    if rule is None:
        raise ValueError("Invalid submission transition")

    target, required_role = rule

    if role != required_role:
        raise PermissionError("Unauthorized submission action")

    if action == "approve" and actor == prepared_by:
        raise PermissionError("Independent approval required")

    return {
        "previous_status": status,
        "status": target,
        "action": action,
        "actor": actor,
        "simulated": True,
        "external_submission": False,
        "regulatory_acceptance": False,
    }
