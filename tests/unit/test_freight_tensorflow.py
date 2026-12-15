import hashlib
import math
from pathlib import Path
from unittest.mock import patch

import pytest

from app.services.analytics import freight_tensorflow as fm


SAMPLE = {
    "distance_km": 850,
    "cargo_tonnes": 18,
    "load_utilization": 0.72,
    "transport_mode": "road",
}


def test_model_identity():
    _, metrics = fm.load_model()
    assert metrics["model_id"] == fm.MODEL_ID
    assert metrics["tensorflow_version"] == "2.22.0"


def test_artifact_integrity():
    directory = (
        Path(fm.__file__).resolve().parents[2]
        / "assets" / "models"
    )

    artifact = directory / f"{fm.MODEL_ID}.keras"

    assert hashlib.sha256(
        artifact.read_bytes()
    ).hexdigest() == (
        "59738959155f7b9c13fa1d230e3015faa"
        "49ceff7a7875f94e772a65f30cc83a7"
    )


def test_model_accuracy():
    _, metrics = fm.load_model()

    assert metrics["model_metrics"]["r2"] >= 0.95
    assert metrics["observed_test_coverage"] >= 0.85

    assert (
        metrics["model_metrics"]["mae_kgco2e"]
        < metrics["baseline_metrics"]["mae_kgco2e"]
    )


def test_inference_without_training():
    with patch.object(
        fm, "train_model",
        side_effect=AssertionError("Unexpected training")
    ):
        result = fm.estimate(SAMPLE)

    assert result["estimated_kgco2e"] == pytest.approx(
        2101.2832, abs=0.001
    )


def test_prediction_interval():
    result = fm.estimate(SAMPLE)

    assert (
        0 <= result["lower_kgco2e"]
        <= result["estimated_kgco2e"]
        <= result["upper_kgco2e"]
    )


def test_assurance_limitations():
    result = fm.estimate(SAMPLE)

    assert result["simulated"] is True
    assert result["independently_verified"] is False
    assert result["human_review_required"] is True


@pytest.mark.parametrize("changes", [
    {"distance_km": -1},
    {"cargo_tonnes": 100},
    {"load_utilization": 0},
    {"transport_mode": "air"},
    {"distance_km": math.nan},
    {"cargo_tonnes": math.inf},
])
def test_invalid_inputs(changes):
    with pytest.raises(ValueError):
        fm.estimate({**SAMPLE, **changes})


def test_tampered_artifact_rejected():
    original = Path.read_bytes

    def tampered(path):
        content = original(path)

        if path.suffix == ".keras":
            return content + b"tampered"

        return content

    fm.load_model.cache_clear()

    try:
        with patch.object(Path, "read_bytes", tampered):
            with pytest.raises(
                RuntimeError, match="integrity"
            ):
                fm.load_model()
    finally:
        fm.load_model.cache_clear()
