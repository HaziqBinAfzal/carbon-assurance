"""Evidence-bound Scope 3 freight emissions estimation."""

import csv
import hashlib
import io
import re

from datetime import datetime
from decimal import Decimal
from time import perf_counter

from app.services.analytics import freight_model as fm
from app.services.analytics import freight_tensorflow as tfm

from app.services.intelligence.evidence_ingestion import (
    MAX_BYTES,
    EvidenceValidationError,
    parse_number,
)


WORKFLOW_ID = "scope3_freight_estimation"

FIELDS = (
    "facility",
    "period",
    "shipment_id",
    "distance_km",
    "cargo_tonnes",
    "load_utilization",
    "transport_mode",
)


def validate_freight_csv(raw: bytes) -> dict:
    """Validate evidence without training or running a model."""

    if not isinstance(raw, bytes):
        raise EvidenceValidationError(
            "Evidence must contain bytes"
        )

    if not 1 <= len(raw) <= MAX_BYTES:
        raise EvidenceValidationError(
            "Invalid evidence size"
        )

    try:
        content = raw.decode("utf-8-sig")

        if "\x00" in content:
            raise EvidenceValidationError(
                "Binary content is not permitted"
            )

        reader = csv.reader(
            io.StringIO(content, newline=""),
            strict=True,
        )

        if next(reader, None) != list(FIELDS):
            raise EvidenceValidationError(
                "Unexpected freight CSV schema"
            )

        values = next(reader, None)

        if values is None or len(values) != len(FIELDS):
            raise EvidenceValidationError(
                "Exactly one complete shipment is required"
            )

        if next(reader, None) is not None:
            raise EvidenceValidationError(
                "Multiple shipments are not yet supported"
            )

        row = dict(zip(FIELDS, values))

    except (UnicodeDecodeError, csv.Error) as exc:
        raise EvidenceValidationError(
            "Invalid UTF-8 CSV evidence"
        ) from exc

    facility = row["facility"].strip()
    period = row["period"].strip()
    shipment_id = row["shipment_id"].strip()

    if not facility or len(facility) > 200:
        raise EvidenceValidationError(
            "Invalid facility name"
        )

    if any(ord(c) < 32 or ord(c) == 127 for c in facility):
        raise EvidenceValidationError(
            "Invalid facility characters"
        )

    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", period):
        raise EvidenceValidationError(
            "Period must use YYYY-MM"
        )

    try:
        datetime.strptime(period, "%Y-%m")
    except ValueError as exc:
        raise EvidenceValidationError(
            "Invalid reporting period"
        ) from exc

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}",
        shipment_id,
    ):
        raise EvidenceValidationError(
            "Invalid shipment identifier"
        )

    inputs = {
        name: float(parse_number(row[name], name))
        for name in (
            "distance_km",
            "cargo_tonnes",
            "load_utilization",
        )
    }

    inputs["transport_mode"] = (
        row["transport_mode"].strip()
    )

    try:
        fm.validate_features(inputs)
    except ValueError as exc:
        raise EvidenceValidationError(str(exc)) from exc

    return {
        "facility": facility,
        "period": period,
        "shipment_id": shipment_id,
        "inputs": inputs,
    }


def tonnes(value):
    return format(
        Decimal(str(value)) / Decimal("1000"),
        "f",
    )


def estimate_freight_csv(raw: bytes) -> dict:
    """Estimate freight emissions without inventory mutation."""

    started = perf_counter()
    trace = []

    def record(stage, status, result, step):
        trace.append({
            "stage": stage,
            "status": status,
            "result": result,
            "duration_ms": round(
                (perf_counter() - step) * 1000, 3
            ),
        })

    step = perf_counter()

    if not isinstance(raw, bytes):
        raise EvidenceValidationError(
            "Evidence must contain bytes"
        )

    if not 1 <= len(raw) <= MAX_BYTES:
        raise EvidenceValidationError(
            "Invalid evidence size"
        )

    digest = hashlib.sha256(raw).hexdigest()

    record(
        "evidence_integrity",
        "completed",
        {
            "sha256": digest,
            "size_bytes": len(raw),
            "authenticity_verified": False,
        },
        step,
    )

    step = perf_counter()

    evidence = validate_freight_csv(raw)

    record(
        "schema_validation",
        "passed",
        {
            **evidence,
            "scope": 3,
            "training_domain_validated": True,
        },
        step,
    )

    step = perf_counter()

    prediction = tfm.estimate(evidence["inputs"])
    _, metrics = tfm.load_model()

    estimated = tonnes(
        prediction["estimated_kgco2e"]
    )

    baseline = tonnes(
        prediction["baseline_kgco2e"]
    )

    lower = tonnes(
        prediction["lower_kgco2e"]
    )

    upper = tonnes(
        prediction["upper_kgco2e"]
    )

    record(
        "ml_estimation",
        "completed",
        {
            "model_id": prediction["model_id"],
            "algorithm": metrics["algorithm"],
            "estimated_tco2e": estimated,
            "synthetic_training_data": True,
        },
        step,
    )

    step = perf_counter()

    record(
        "baseline_comparison",
        "completed",
        {
            "baseline_tco2e": baseline,
            "estimated_tco2e": estimated,
            "difference_tco2e": format(
                Decimal(estimated) - Decimal(baseline),
                "f",
            ),
            "factor_status": "illustrative",
            "baseline_is_ground_truth": False,
        },
        step,
    )

    step = perf_counter()

    record(
        "uncertainty_assessment",
        "completed",
        {
            "method": "split_conformal",
            "lower_tco2e": lower,
            "upper_tco2e": upper,
            "target_coverage":
                metrics["interval_target_coverage"],
            "observed_synthetic_test_coverage":
                metrics["observed_test_coverage"],
            "real_world_coverage_verified": False,
        },
        step,
    )

    step = perf_counter()

    record(
        "assurance_review",
        "pending",
        {
            "source_authenticity": "not_verified",
            "scope3_classification_verified": False,
            "independent_assurance": "not_granted",
            "regulatory_compliance": "not_determined",
            "human_review_required": True,
        },
        step,
    )

    return {
        "schema_version": "veridian-verification-v1",
        "workflow": WORKFLOW_ID,
        "status": "estimate_generated",
        "evidence_sha256": digest,
        **evidence,
        "scope": 3,
        "scope3_classification_verified": False,
        "emissions_type": "model_estimated",
        "estimated_tco2e": estimated,
        "baseline_tco2e": baseline,
        "prediction_interval": {
            "method": "split_conformal",
            "lower_tco2e": lower,
            "upper_tco2e": upper,
            "target_coverage":
                metrics["interval_target_coverage"],
            "observed_synthetic_test_coverage":
                metrics["observed_test_coverage"],
            "real_world_coverage_verified": False,
        },
        "model_id": prediction["model_id"],
        "model_metrics": metrics,
        "synthetic_training_data": True,
        "simulated": True,
        "factor_status": "illustrative",
        "source_authenticity": "not_verified",
        "independent_assurance": "not_granted",
        "regulatory_compliance": "not_determined",
        "human_review_required": True,
        "inventory_updated": False,
        "credit_deductions_applied": False,
        "execution_trace": trace,
        "duration_ms": round(
            (perf_counter() - started) * 1000, 3
        ),
    }
