import pytest

from app.services.analytics.esg_model import (
    generate_dataset,
    train_model,
    classify,
)


def scenario():

    return {
        "claimed_change_pct": -20,
        "actual_change_pct": 25,
        "discrepancy_pp": 45,
        "evidence_coverage": 1.0,
        "estimated_data_ratio": 0.0,
        "independent_assurance": 0,
    }


def test_dataset_size():

    features, labels = generate_dataset()

    assert features.shape == (4000, 6)
    assert len(labels) == 4000
    assert set(labels) == {0, 1}


def test_held_out_evaluation():

    _, metrics = train_model()

    assert metrics["training_size"] == 3000
    assert metrics["testing_size"] == 1000
    assert metrics["roc_auc"] > 0.80
    assert metrics["f1"] > 0.75


def test_classification_score():

    result = classify(scenario())

    assert 0 <= result["risk_score"] <= 1
    assert result["human_review_required"] is True
    assert result["fraud_determination"] is False


def test_reproducible_classification():

    assert classify(scenario()) == classify(scenario())


def test_relative_risk():

    inconsistent = classify(scenario())

    consistent = classify({
        **scenario(),
        "claimed_change_pct": 25,
        "discrepancy_pp": 0,
    })

    assert (
        inconsistent["risk_score"]
        > consistent["risk_score"]
    )


def test_outside_domain():

    result = classify({
        **scenario(),
        "actual_change_pct": 200,
        "discrepancy_pp": 220,
    })

    assert result["risk_score"] is None
    assert result["classification"] == "outside_training_domain"


@pytest.mark.parametrize("field,value", [
    ("discrepancy_pp", 5),
    ("evidence_coverage", 1.5),
    ("estimated_data_ratio", -1),
    ("independent_assurance", 2),
    ("actual_change_pct", float("nan")),
])
def test_invalid_features(field, value):

    values = scenario()
    values[field] = value

    with pytest.raises(ValueError):
        classify(values)
