import pytest

from app.services.analytics.freight_model import (
    generate_dataset,
    train_model,
    estimate,
)


def sample():
    return {
        "distance_km": 850,
        "cargo_tonnes": 18,
        "load_utilization": 0.72,
        "transport_mode": "road",
    }


def test_dataset():
    records, targets = generate_dataset()
    assert len(records) == 3000
    assert len(targets) == 3000
    assert all(targets >= 0)


def test_dataset_split():
    _, metrics = train_model()
    assert metrics["training_size"] == 2100
    assert metrics["calibration_size"] == 450
    assert metrics["testing_size"] == 450


def test_model_quality():
    _, metrics = train_model()
    assert metrics["model_metrics"]["r2"] > 0.80
    assert metrics["model_metrics"]["mae_kgco2e"] >= 0
    assert metrics["model_metrics"]["rmse_kgco2e"] >= 0


def test_prediction_interval():
    prediction = estimate(sample())

    assert prediction["estimated_kgco2e"] > 0

    assert (
        prediction["lower_kgco2e"]
        <= prediction["estimated_kgco2e"]
        <= prediction["upper_kgco2e"]
    )

    assert prediction["independently_verified"] is False


def test_reproducible_prediction():
    assert estimate(sample()) == estimate(sample())


@pytest.mark.parametrize("field,value", [
    ("distance_km", -1),
    ("distance_km", 9000),
    ("cargo_tonnes", 100),
    ("load_utilization", 0),
    ("load_utilization", 1.5),
    ("transport_mode", "air"),
    ("cargo_tonnes", float("nan")),
])
def test_invalid_inputs(field, value):

    row = sample()
    row[field] = value

    with pytest.raises(ValueError):
        estimate(row)
