import numpy as np

from functools import lru_cache

from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)


MODEL_ID = "industrial-isolation-forest-v1"

METER_POWER = {
    "ELECTRICITY-001": 1700,
    "FUEL-001": 820,
}

SEED = 175


@lru_cache(maxsize=2)
def train_detector(meter_id):

    if meter_id not in METER_POWER:
        raise ValueError("Unsupported meter")

    rng = np.random.default_rng(SEED)

    nominal = METER_POWER[meter_id]

    # Synthetic normal operating range.
    training = rng.uniform(
        nominal * 0.85,
        nominal * 1.15,
        size=1500,
    ).reshape(-1, 1)

    model = IsolationForest(
        n_estimators=100,
        contamination=0.02,
        random_state=SEED,
        n_jobs=2,
    )

    model.fit(training)

    normal_test = rng.uniform(
        nominal * 0.85,
        nominal * 1.15,
        size=300,
    )

    high_test = rng.uniform(
        nominal * 1.8,
        nominal * 3.0,
        size=100,
    )

    low_test = rng.uniform(
        nominal * 0.05,
        nominal * 0.35,
        size=100,
    )

    testing = np.concatenate([
        normal_test,
        high_test,
        low_test,
    ])

    expected = np.concatenate([
        np.zeros(300),
        np.ones(200),
    ])

    predicted = (
        model.predict(testing.reshape(-1, 1)) == -1
    ).astype(int)

    metrics = {
        "model_id": MODEL_ID,
        "meter_id": meter_id,
        "algorithm": "IsolationForest",
        "training_records": 1500,
        "testing_records": 500,
        "synthetic_data": True,
        "precision": float(
            precision_score(
                expected, predicted,
                zero_division=0
            )
        ),
        "recall": float(
            recall_score(
                expected, predicted,
                zero_division=0
            )
        ),
        "f1": float(
            f1_score(
                expected, predicted,
                zero_division=0
            )
        ),
        "confusion_matrix": confusion_matrix(
            expected, predicted,
            labels=[0, 1]
        ).tolist(),
        "nominal_power_kw": nominal,
        "contamination": 0.02,
    }

    return model, metrics


def detect(meter_id, quantity_kwh, interval_seconds):

    quantity = float(quantity_kwh)
    interval = float(interval_seconds)

    if (
        not np.isfinite(quantity)
        or not np.isfinite(interval)
        or quantity < 0
        or interval <= 0
    ):
        raise ValueError("Invalid telemetry measurement")

    power = quantity * 3600 / interval

    model, metrics = train_detector(meter_id)

    features = np.array([[power]])

    score = float(
        model.decision_function(features)[0]
    )

    anomalous = bool(model.predict(features)[0] == -1)

    nominal = METER_POWER[meter_id]

    deviation = (power - nominal) / nominal * 100

    severity = None
    category = None

    if anomalous:

        severity = (
            "high"
            if abs(deviation) >= 50
            else "medium"
        )

        category = (
            "high_consumption"
            if deviation > 0
            else "low_consumption"
        )

    return {
        "model_id": MODEL_ID,
        "meter_id": meter_id,
        "anomalous": anomalous,
        "decision_score": round(score, 8),
        "estimated_power_kw": round(power, 4),
        "nominal_power_kw": nominal,
        "deviation_pct": round(deviation, 4),
        "severity": severity,
        "category": category,
        "simulated": True,
        "human_review_required": anomalous,
    }
