from decimal import Decimal

import pytest

from app.services.intelligence.planner import Intent

from app.services.intelligence.workflow_registry import (
    WORKFLOWS,
    WorkflowUnavailable,
    resolve_workflow,
    execute_workflow,
)


RAW = (
    b"facility,period,activity_type,quantity,unit,"
    b"factor_kg_co2e_per_unit,reported_tco2e\n"
    b"Site A,2026-03,electricity,10000,kWh,0.40,3.00\n"
)


def test_scope2_registered():
    workflow = resolve_workflow(Intent.SCOPE2)

    assert workflow.intent is Intent.SCOPE2
    assert workflow.engine == "emissions"
    assert workflow.media_type == "text/csv"
    assert workflow.workflow_id == (
        "scope2_electricity_verification"
    )


def test_registry_is_immutable():
    with pytest.raises(TypeError):
        WORKFLOWS[Intent.SCOPE1] = WORKFLOWS[Intent.SCOPE2]


@pytest.mark.parametrize(
    "intent",
    [
        intent for intent in Intent
        if intent not in {
            Intent.SCOPE1,
            Intent.SCOPE2,
            Intent.SCOPE3,
            Intent.LEDGER,
            Intent.ASSURANCE,
            Intent.GREENWASHING,
            Intent.COMPLIANCE,
            Intent.QUALITY,
        }
    ],
)
def test_unimplemented_intents_rejected(intent):
    with pytest.raises(WorkflowUnavailable):
        resolve_workflow(intent)


@pytest.mark.parametrize(
    "intent",
    [
        None,
        123,
        {},
        [],
        "verify_scope2_electricity",
        "execute_shell_command",
    ],
)
def test_invalid_intents_rejected(intent):
    with pytest.raises(WorkflowUnavailable):
        resolve_workflow(intent)


def test_existing_calculation_preserved():
    result = execute_workflow(Intent.SCOPE2, RAW)

    assert result["workflow"] == (
        "scope2_electricity_verification"
    )

    assert Decimal(result["calculated_tco2e"]) == Decimal("4")
    assert Decimal(result["reported_tco2e"]) == Decimal("3")
    assert Decimal(result["difference_tco2e"]) == Decimal("1")

    assert result["finding"] == "understatement"
    assert result["independent_assurance"] == "not_granted"
    assert result["regulatory_compliance"] == "not_determined"

    assert len(result["execution_trace"]) == 5


def test_nonbytes_evidence_rejected():
    with pytest.raises(ValueError):
        execute_workflow(Intent.SCOPE2, RAW.decode())


def test_unsupported_workflow_cannot_execute():
    with pytest.raises(WorkflowUnavailable):
        execute_workflow(Intent.UNSUPPORTED, RAW)


GAS_RAW = (
    b"facility,period,activity_type,quantity,unit,"
    b"factor_kg_co2e_per_unit,reported_tco2e\n"
    b"Site A,2026-03,natural_gas,5000,kWh,0.20,0.80\n"
)


def test_scope1_registered():
    workflow = resolve_workflow(Intent.SCOPE1)

    assert workflow.intent is Intent.SCOPE1
    assert workflow.engine == "emissions"
    assert workflow.media_type == "text/csv"
    assert workflow.workflow_id == (
        "scope1_natural_gas_verification"
    )


def test_scope1_registry_execution():
    result = execute_workflow(Intent.SCOPE1, GAS_RAW)

    assert result["scope"] == 1
    assert Decimal(result["calculated_tco2e"]) == Decimal("1")
    assert Decimal(result["difference_tco2e"]) == Decimal("0.2")
    assert result["finding"] == "understatement"
    assert result["organizational_boundary_verified"] is False


def test_exact_registered_workflows():
    assert set(WORKFLOWS) == {
        Intent.SCOPE1,
        Intent.SCOPE2,
        Intent.SCOPE3,
        Intent.LEDGER,
        Intent.ASSURANCE,
        Intent.GREENWASHING,
        Intent.COMPLIANCE,
        Intent.QUALITY,
    }


def test_scope1_rejects_electricity():
    from app.services.intelligence.evidence_ingestion import (
        EvidenceValidationError,
    )

    with pytest.raises(EvidenceValidationError):
        execute_workflow(Intent.SCOPE1, RAW)


def test_scope2_rejects_natural_gas():
    from app.services.intelligence.evidence_ingestion import (
        EvidenceValidationError,
    )

    with pytest.raises(EvidenceValidationError):
        execute_workflow(Intent.SCOPE2, GAS_RAW)


@pytest.mark.parametrize("intent,raw", [
    (Intent.SCOPE1, GAS_RAW),
    (Intent.SCOPE2, RAW),
])
def test_validation_does_not_calculate(
    monkeypatch, intent, raw
):
    from app.services.intelligence import evidence_ingestion
    from app.services.intelligence.workflow_registry import (
        validate_workflow,
    )

    def forbidden(*args, **kwargs):
        pytest.fail("Calculation occurred during validation")

    monkeypatch.setattr(
        evidence_ingestion,
        "calculate_tonnes",
        forbidden,
    )

    result = validate_workflow(intent, raw)

    assert result["facility"] == "Site A"
    assert result["quantity"] > 0


@pytest.mark.parametrize("intent,raw", [
    (Intent.SCOPE1, RAW),
    (Intent.SCOPE2, GAS_RAW),
])
def test_validation_rejects_cross_workflow(intent, raw):
    from app.services.intelligence.evidence_ingestion import (
        EvidenceValidationError,
    )
    from app.services.intelligence.workflow_registry import (
        validate_workflow,
    )

    with pytest.raises(EvidenceValidationError):
        validate_workflow(intent, raw)


@pytest.mark.parametrize("intent,raw", [
    (Intent.SCOPE1, GAS_RAW),
    (Intent.SCOPE2, RAW),
])
def test_deterministic_energy_summary(intent, raw):
    from app.services.intelligence.workflow_registry import (
        summarize_workflow,
    )

    result = execute_workflow(intent, raw)
    summary = summarize_workflow(intent, result)

    assert summary == (
        f"Calculated emissions: "
        f"{result['calculated_tco2e']} tCO2e. "
        f"Reported emissions: "
        f"{result['reported_tco2e']} tCO2e. "
        f"Finding: {result['finding']}. "
        "Independent assurance has not been granted."
    )


def test_summary_rejects_workflow_mismatch():
    from app.services.intelligence.workflow_registry import (
        summarize_workflow,
    )

    result = execute_workflow(Intent.SCOPE2, RAW)

    with pytest.raises(RuntimeError):
        summarize_workflow(Intent.SCOPE1, result)


def test_unregistered_validation_rejected():
    from app.services.intelligence.workflow_registry import (
        validate_workflow,
    )

    with pytest.raises(WorkflowUnavailable):
        validate_workflow(Intent.UNSUPPORTED, RAW)


def test_validation_rejects_nonbytes():
    from app.services.intelligence.workflow_registry import (
        validate_workflow,
    )

    with pytest.raises(ValueError):
        validate_workflow(Intent.SCOPE2, RAW.decode())


FREIGHT_RAW = (
    b"facility,period,shipment_id,distance_km,"
    b"cargo_tonnes,load_utilization,transport_mode\n"
    b"Site A,2026-03,FREIGHT-001,850,18,0.72,road\n"
)


def test_scope3_registered():
    workflow = resolve_workflow(Intent.SCOPE3)

    assert workflow.engine == "emissions"
    assert workflow.media_type == "text/csv"
    assert workflow.workflow_id == "scope3_freight_estimation"


def test_scope3_registry_execution():
    result = execute_workflow(Intent.SCOPE3, FREIGHT_RAW)

    assert result["scope"] == 3
    assert result["emissions_type"] == "model_estimated"
    assert result["inventory_updated"] is False

    assert Decimal(result["estimated_tco2e"]) == pytest.approx(
        Decimal("2.1012832"),
        abs=Decimal("0.000001"),
    )


def test_scope3_validation_without_inference(monkeypatch):
    from app.services.intelligence import scope3_adapter
    from app.services.intelligence.workflow_registry import (
        validate_workflow,
    )

    def forbidden(*args, **kwargs):
        pytest.fail("ML inference occurred before confirmation")

    monkeypatch.setattr(
        scope3_adapter.fm, "estimate", forbidden
    )

    monkeypatch.setattr(
        scope3_adapter.fm, "train_model", forbidden
    )

    result = validate_workflow(Intent.SCOPE3, FREIGHT_RAW)

    assert result["shipment_id"] == "FREIGHT-001"


def test_scope3_summary_preserves_limitations():
    from app.services.intelligence.workflow_registry import (
        summarize_workflow,
    )

    result = execute_workflow(Intent.SCOPE3, FREIGHT_RAW)
    summary = summarize_workflow(Intent.SCOPE3, result)

    assert "Estimated Scope 3" in summary
    assert "synthetic training data" in summary
    assert "Independent assurance has not been granted" in summary
    assert "inventory was not updated" in summary


@pytest.mark.parametrize("intent,raw", [
    (Intent.SCOPE3, RAW),
    (Intent.SCOPE3, GAS_RAW),
    (Intent.SCOPE1, FREIGHT_RAW),
    (Intent.SCOPE2, FREIGHT_RAW),
])
def test_freight_cross_workflow_rejection(intent, raw):
    from app.services.intelligence.evidence_ingestion import (
        EvidenceValidationError,
    )

    with pytest.raises(EvidenceValidationError):
        execute_workflow(intent, raw)
