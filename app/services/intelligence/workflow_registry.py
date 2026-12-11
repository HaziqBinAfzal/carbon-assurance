"""Explicit registry of permitted intelligence workflows."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Callable

from app.services.intelligence.planner import Intent

from app.services.intelligence.evidence_ingestion import (
    verify_electricity_csv,
    verify_natural_gas_csv,
)


@dataclass(frozen=True, slots=True)
class Workflow:
    intent: Intent
    workflow_id: str
    engine: str
    media_type: str
    execute: Callable[[bytes], dict]


_SCOPE2 = Workflow(
    intent=Intent.SCOPE2,
    workflow_id="scope2_electricity_verification",
    engine="emissions",
    media_type="text/csv",
    execute=verify_electricity_csv,
)


_SCOPE1 = Workflow(
    intent=Intent.SCOPE1,
    workflow_id="scope1_natural_gas_verification",
    engine="emissions",
    media_type="text/csv",
    execute=verify_natural_gas_csv,
)


WORKFLOWS = MappingProxyType({
    Intent.SCOPE1: _SCOPE1,
    Intent.SCOPE2: _SCOPE2,
})


class WorkflowUnavailable(ValueError):
    """No authorized adapter exists for the requested intent."""


def resolve_workflow(intent: Intent) -> Workflow:
    if not isinstance(intent, Intent):
        raise WorkflowUnavailable("Invalid workflow intent")

    workflow = WORKFLOWS.get(intent)

    if workflow is None:
        raise WorkflowUnavailable("Workflow not implemented")

    return workflow


def execute_workflow(intent: Intent, raw: bytes) -> dict:
    workflow = resolve_workflow(intent)

    if not isinstance(raw, bytes):
        raise ValueError("Evidence must contain bytes")

    result = workflow.execute(raw)

    if not isinstance(result, dict):
        raise RuntimeError("Invalid workflow result")

    if result.get("workflow") != workflow.workflow_id:
        raise RuntimeError("Workflow identity mismatch")

    if not isinstance(result.get("execution_trace"), list):
        raise RuntimeError("Missing execution trace")

    return result
