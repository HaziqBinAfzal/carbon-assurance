"""Explicit registry of permitted intelligence workflows."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Callable

from app.services.intelligence.planner import Intent

from app.services.intelligence.evidence_ingestion import (
    validate_electricity_csv,
    validate_natural_gas_csv,
    verify_electricity_csv,
    verify_natural_gas_csv,
)


@dataclass(frozen=True, slots=True)
class Workflow:
    intent: Intent
    workflow_id: str
    engine: str
    media_type: str
    validate: Callable[[bytes], dict]
    execute: Callable[[bytes], dict]
    summarize: Callable[[dict], str]


def summarize_energy(result: dict) -> str:
    return (
        f"Calculated emissions: "
        f"{result['calculated_tco2e']} tCO2e. "
        f"Reported emissions: "
        f"{result['reported_tco2e']} tCO2e. "
        f"Finding: {result['finding']}. "
        "Independent assurance has not been granted."
    )


_SCOPE2 = Workflow(
    intent=Intent.SCOPE2,
    workflow_id="scope2_electricity_verification",
    engine="emissions",
    media_type="text/csv",
    validate=validate_electricity_csv,
    execute=verify_electricity_csv,
    summarize=summarize_energy,
)


_SCOPE1 = Workflow(
    intent=Intent.SCOPE1,
    workflow_id="scope1_natural_gas_verification",
    engine="emissions",
    media_type="text/csv",
    validate=validate_natural_gas_csv,
    execute=verify_natural_gas_csv,
    summarize=summarize_energy,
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


def validate_workflow(intent: Intent, raw: bytes) -> dict:
    """Validate evidence without executing the adapter."""

    workflow = resolve_workflow(intent)

    if not isinstance(raw, bytes):
        raise ValueError("Evidence must contain bytes")

    result = workflow.validate(raw)

    if not isinstance(result, dict):
        raise RuntimeError("Invalid validation result")

    return result


def summarize_workflow(intent: Intent, result: dict) -> str:
    """Generate a deterministic workflow-specific summary."""

    workflow = resolve_workflow(intent)

    if not isinstance(result, dict):
        raise RuntimeError("Invalid workflow result")

    if result.get("workflow") != workflow.workflow_id:
        raise RuntimeError("Workflow identity mismatch")

    summary = workflow.summarize(result)

    if (
        not isinstance(summary, str)
        or not summary.strip()
        or len(summary) > 32000
    ):
        raise RuntimeError("Invalid workflow summary")

    return summary
