import hashlib

from decimal import Decimal

import pytest

from app.services.intelligence import scope3_adapter as adapter

from app.services.intelligence.evidence_ingestion import (
    EvidenceValidationError,
)


RAW = (
    b"facility,period,shipment_id,distance_km,"
    b"cargo_tonnes,load_utilization,transport_mode\n"
    b"Site A,2026-03,FREIGHT-001,850,18,0.72,road\n"
)


def test_validation_without_inference(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Validation must not run inference")

    monkeypatch.setattr(adapter.fm, "estimate", forbidden)
    monkeypatch.setattr(adapter.fm, "train_model", forbidden)

    result = adapter.validate_freight_csv(RAW)

    assert result["shipment_id"] == "FREIGHT-001"
    assert result["inputs"]["distance_km"] == 850
    assert result["inputs"]["cargo_tonnes"] == 18


def test_actual_estimation():
    result = adapter.estimate_freight_csv(RAW)

    assert result["scope"] == 3
    assert result["workflow"] == "scope3_freight_estimation"

    assert result["model_id"] == "scope3-freight-tensorflow-v1"

    assert Decimal(result["estimated_tco2e"]) == pytest.approx(
        Decimal("2.1012832"),
        abs=Decimal("0.000001"),
    )

    assert Decimal(result["baseline_tco2e"]) == Decimal("1.836")


def test_prediction_interval():
    result = adapter.estimate_freight_csv(RAW)
    interval = result["prediction_interval"]

    assert (
        Decimal(interval["lower_tco2e"])
        <= Decimal(result["estimated_tco2e"])
        <= Decimal(interval["upper_tco2e"])
    )

    assert interval["target_coverage"] == 0.90
    assert interval["real_world_coverage_verified"] is False


def test_model_provenance():
    result = adapter.estimate_freight_csv(RAW)
    metrics = result["model_metrics"]

    assert metrics["synthetic_data"] is True
    assert metrics["dataset_size"] == 3000
    assert len(metrics["dataset_sha256"]) == 64

    assert (
        metrics["model_metrics"]["mae_kgco2e"]
        < metrics["baseline_metrics"]["mae_kgco2e"]
    )


def test_evidence_integrity():
    result = adapter.estimate_freight_csv(RAW)

    assert result["evidence_sha256"] == (
        hashlib.sha256(RAW).hexdigest()
    )


def test_assurance_boundaries():
    result = adapter.estimate_freight_csv(RAW)

    assert result["simulated"] is True
    assert result["human_review_required"] is True
    assert result["independent_assurance"] == "not_granted"
    assert result["regulatory_compliance"] == "not_determined"
    assert result["scope3_classification_verified"] is False
    assert result["inventory_updated"] is False
    assert result["credit_deductions_applied"] is False


def test_execution_trace():
    result = adapter.estimate_freight_csv(RAW)

    assert [
        event["stage"]
        for event in result["execution_trace"]
    ] == [
        "evidence_integrity",
        "schema_validation",
        "ml_estimation",
        "baseline_comparison",
        "uncertainty_assessment",
        "assurance_review",
    ]

    assert result["execution_trace"][-1]["status"] == "pending"

    assert all(
        event["duration_ms"] >= 0
        for event in result["execution_trace"]
    )


@pytest.mark.parametrize("raw", [
    b"",
    b"\xff",
    b"\x00",
    RAW.replace(b"850", b"-1"),
    RAW.replace(b"850", b"9000"),
    RAW.replace(b",18,", b",100,"),
    RAW.replace(b"0.72", b"0"),
    RAW.replace(b"0.72", b"1.5"),
    RAW.replace(b"road", b"air"),
    RAW.replace(b"850", b"NaN"),
    RAW.replace(b"850", b"Infinity"),
    RAW.replace(b"2026-03", b"2026-13"),
    RAW.replace(b"FREIGHT-001", b"../shipment"),
    RAW.replace(b"facility", b"company"),
    RAW.replace(b"Site A", b""),
    RAW + RAW.splitlines()[1] + b"\n",
    b"x" * (adapter.MAX_BYTES + 1),
])
def test_invalid_evidence(raw):
    with pytest.raises(EvidenceValidationError):
        adapter.validate_freight_csv(raw)
