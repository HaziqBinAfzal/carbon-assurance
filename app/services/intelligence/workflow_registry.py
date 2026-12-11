"""Explicit registry of permitted intelligence workflows."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Callable

from app.services.intelligence.planner import Intent

from app.services.intelligence.compliance_workflow import (
    validate_compliance_csv,
    execute_compliance_csv,
    summarize_compliance,
)

from app.services.intelligence.quality_workflow import (
    validate_quality_csv,
    execute_quality_csv,
    summarize_quality,
)


from app.services.intelligence.greenwashing_workflow import (
    WORKFLOW_ID as GREENWASHING_WORKFLOW_ID,
    validate_greenwashing_csv,
    execute_greenwashing_csv,
    summarize_greenwashing,
)

from app.services.intelligence.assurance_workflow import (
    WORKFLOW_ID as ASSURANCE_WORKFLOW_ID,
    validate_assurance_csv,
    execute_assurance_csv,
    summarize_assurance,
)


from app.services.intelligence.ledger_workflow import (
    WORKFLOW_ID as LEDGER_WORKFLOW_ID,
    validate_ledger_csv,
    execute_ledger_csv,
    summarize_ledger,
)


from app.services.intelligence.evidence_ingestion import (
    validate_electricity_csv,
    validate_natural_gas_csv,
    verify_electricity_csv,
    verify_natural_gas_csv,
)




from app.services.intelligence.scope3_adapter import (
    WORKFLOW_ID as SCOPE3_WORKFLOW_ID,
    validate_freight_csv,
    estimate_freight_csv,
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


def summarize_freight(result: dict) -> str:
    interval = result["prediction_interval"]

    return (
        f"Estimated Scope 3 freight emissions: "
        f"{result['estimated_tco2e']} tCO2e. "
        f"Conventional baseline: "
        f"{result['baseline_tco2e']} tCO2e. "
        f"Prediction interval: "
        f"{interval['lower_tco2e']} to "
        f"{interval['upper_tco2e']} tCO2e. "
        "The model uses synthetic training data. "
        "Real-world accuracy has not been established. "
        "Independent assurance has not been granted. "
        "The official emissions inventory was not updated."
    )


_SCOPE3 = Workflow(
    intent=Intent.SCOPE3,
    workflow_id=SCOPE3_WORKFLOW_ID,
    engine="emissions",
    media_type="text/csv",
    validate=validate_freight_csv,
    execute=estimate_freight_csv,
    summarize=summarize_freight,
)



_LEDGER = Workflow(
    intent=Intent.LEDGER,
    workflow_id=LEDGER_WORKFLOW_ID,
    engine="ledger",
    media_type="text/csv",
    validate=validate_ledger_csv,
    execute=execute_ledger_csv,
    summarize=summarize_ledger,
)


_ASSURANCE = Workflow(
    intent=Intent.ASSURANCE,
    workflow_id=ASSURANCE_WORKFLOW_ID,
    engine="assurance",
    media_type="text/csv",
    validate=validate_assurance_csv,
    execute=execute_assurance_csv,
    summarize=summarize_assurance,
)


_GREENWASHING = Workflow(
    intent=Intent.GREENWASHING,
    workflow_id=GREENWASHING_WORKFLOW_ID,
    engine="greenwashing",
    media_type="text/csv",
    validate=validate_greenwashing_csv,
    execute=execute_greenwashing_csv,
    summarize=summarize_greenwashing,
)


_COMPLIANCE = Workflow(
    intent=Intent.COMPLIANCE,
    workflow_id="regulatory_readiness_review",
    engine="compliance",
    media_type="text/csv",
    validate=validate_compliance_csv,
    execute=execute_compliance_csv,
    summarize=summarize_compliance,
)

_QUALITY = Workflow(
    intent=Intent.QUALITY,
    workflow_id="software_quality_review",
    engine="devsecops",
    media_type="text/csv",
    validate=validate_quality_csv,
    execute=execute_quality_csv,
    summarize=summarize_quality,
)

WORKFLOWS = MappingProxyType({
    Intent.COMPLIANCE: _COMPLIANCE,
    Intent.QUALITY: _QUALITY,
    Intent.SCOPE1: _SCOPE1,
    Intent.SCOPE2: _SCOPE2,
    Intent.SCOPE3: _SCOPE3,
    Intent.LEDGER: _LEDGER,
    Intent.ASSURANCE: _ASSURANCE,
    Intent.GREENWASHING: _GREENWASHING,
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
