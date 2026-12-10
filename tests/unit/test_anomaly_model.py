import pytest

from app.services.analytics.anomaly_model import (
    train_detector,
    detect,
)


@pytest.mark.parametrize("meter", [
    "ELECTRICITY-001",
    "FUEL-001",
])
def test_model_evaluation(meter):

    _, metrics = train_detector(meter)

    assert metrics["training_records"] == 1500
    assert metrics["testing_records"] == 500
    assert metrics["recall"] > 0.90
    assert metrics["f1"] > 0.85


@pytest.mark.parametrize("meter,power", [
    ("ELECTRICITY-001", 1700),
    ("FUEL-001", 820),
])
def test_nominal_consumption(meter, power):

    result = detect(meter, power * 10 / 3600, 10)

    assert result["anomalous"] is False


@pytest.mark.parametrize("meter,power", [
    ("ELECTRICITY-001", 5000),
    ("FUEL-001", 2500),
])
def test_consumption_spike(meter, power):

    result = detect(meter, power * 10 / 3600, 10)

    assert result["anomalous"] is True
    assert result["severity"] == "high"
    assert result["category"] == "high_consumption"


def test_low_consumption():

    result = detect("ELECTRICITY-001", 0.1, 10)

    assert result["anomalous"] is True
    assert result["category"] == "low_consumption"


def test_invalid_interval():

    with pytest.raises(ValueError):
        detect("ELECTRICITY-001", 1, 0)


def test_unknown_meter():

    with pytest.raises(ValueError):
        detect("UNKNOWN", 1, 10)
