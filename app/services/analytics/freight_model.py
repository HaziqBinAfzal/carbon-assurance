import hashlib
import json
import math

from functools import lru_cache

import numpy as np
import sklearn

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.model_selection import train_test_split


MODEL_ID = "scope3-freight-rf-v1"
SEED = 175

MODES = {
    "road": 0.12,
    "rail": 0.028,
    "sea": 0.016,
}

FEATURES = [
    "distance_km",
    "cargo_tonnes",
    "load_utilization",
    "transport_mode",
]


def conventional_estimate(row):
    return (
        row["distance_km"] *
        row["cargo_tonnes"] *
        MODES[row["transport_mode"]]
    )


def generate_dataset(count=3000):

    rng = np.random.default_rng(SEED)

    records = []
    targets = []

    for _ in range(count):

        mode = str(rng.choice(list(MODES)))

        row = {
            "distance_km": round(
                float(rng.uniform(100, 5000)), 2
            ),
            "cargo_tonnes": round(
                float(rng.uniform(2, 30)), 2
            ),
            "load_utilization": round(
                float(rng.uniform(0.35, 1.0)), 3
            ),
            "transport_mode": mode,
        }

        baseline = conventional_estimate(row)

        utilization_adjustment = (
            0.65 + 0.35 / row["load_utilization"]
        )

        distance_adjustment = (
            1.12 if row["distance_km"] < 500
            else 1.0
        )

        noise = float(rng.normal(1.0, 0.04))

        emissions = max(
            0.0,
            baseline *
            utilization_adjustment *
            distance_adjustment *
            noise
        )

        records.append(row)
        targets.append(round(emissions, 4))

    return records, np.array(targets)


def validate_features(row):

    bounds = {
        "distance_km": (100, 5000),
        "cargo_tonnes": (2, 30),
        "load_utilization": (0.35, 1.0),
    }

    for name, (minimum, maximum) in bounds.items():

        value = float(row[name])

        if not math.isfinite(value):
            raise ValueError(f"Non-finite input: {name}")

        if not minimum <= value <= maximum:
            raise ValueError(
                f"Outside training domain: {name}"
            )

    if row["transport_mode"] not in MODES:
        raise ValueError("Unsupported transport mode")


def matrix(records):
    return np.array([
        [row[name] for name in FEATURES]
        for row in records
    ], dtype=object)


def evaluate(actual, predicted):

    return {
        "mae_kgco2e": float(
            mean_absolute_error(actual, predicted)
        ),
        "rmse_kgco2e": float(
            np.sqrt(mean_squared_error(actual, predicted))
        ),
        "r2": float(r2_score(actual, predicted)),
    }


@lru_cache(maxsize=1)
def train_model():

    records, targets = generate_dataset()

    indices = np.arange(len(records))

    training, remaining = train_test_split(
        indices,
        test_size=0.30,
        random_state=SEED,
    )

    calibration, testing = train_test_split(
        remaining,
        test_size=0.50,
        random_state=SEED,
    )

    processor = ColumnTransformer([
        (
            "numeric",
            "passthrough",
            [0, 1, 2]
        ),
        (
            "transport",
            OneHotEncoder(handle_unknown="error"),
            [3]
        ),
    ])

    pipeline = Pipeline([
        ("preprocessing", processor),
        ("regressor", RandomForestRegressor(
            n_estimators=120,
            max_depth=18,
            min_samples_leaf=2,
            random_state=SEED,
            n_jobs=2,
        )),
    ])

    features = matrix(records)

    pipeline.fit(
        features[training],
        targets[training]
    )

    calibration_predictions = pipeline.predict(
        features[calibration]
    )

    residuals = np.abs(
        targets[calibration] -
        calibration_predictions
    )

    # Split-conformal absolute residual interval.
    # Target marginal coverage: 90%.
    rank = math.ceil(
        (len(residuals) + 1) * 0.90
    )

    radius = float(
        np.sort(residuals)[
            min(rank, len(residuals)) - 1
        ]
    )

    predicted = pipeline.predict(
        features[testing]
    )

    baseline = np.array([
        conventional_estimate(records[i])
        for i in testing
    ])

    coverage = float(np.mean(
        np.abs(targets[testing] - predicted) <= radius
    ))

    fingerprint = hashlib.sha256(
        json.dumps({
            "records": records,
            "targets": targets.tolist(),
        }, sort_keys=True).encode()
    ).hexdigest()

    metrics = {
        "model_id": MODEL_ID,
        "algorithm": "RandomForestRegressor",
        "sklearn_version": sklearn.__version__,
        "dataset_sha256": fingerprint,
        "synthetic_data": True,
        "dataset_size": len(records),
        "training_size": len(training),
        "calibration_size": len(calibration),
        "testing_size": len(testing),
        "random_seed": SEED,
        "model_metrics": evaluate(
            targets[testing],
            predicted
        ),
        "baseline_metrics": evaluate(
            targets[testing],
            baseline
        ),
        "interval_target_coverage": 0.90,
        "observed_test_coverage": coverage,
        "interval_radius_kgco2e": radius,
        "feature_importance": dict(zip(
            pipeline.named_steps[
                "preprocessing"
            ].get_feature_names_out(FEATURES).tolist(),
            pipeline.named_steps[
                "regressor"
            ].feature_importances_.tolist(),
        )),
        "limitations": [
            "Training labels are generated synthetically.",
            "Emission coefficients are illustrative.",
            "No real-world freight validation performed.",
            "Prediction intervals depend on distribution assumptions.",
        ],
    }

    return pipeline, metrics


def estimate(row):

    validate_features(row)

    model, metrics = train_model()

    prediction = float(
        model.predict(matrix([row]))[0]
    )

    baseline = conventional_estimate(row)

    radius = metrics["interval_radius_kgco2e"]

    return {
        "model_id": MODEL_ID,
        "inputs": row,
        "estimated_kgco2e": round(prediction, 4),
        "baseline_kgco2e": round(baseline, 4),
        "lower_kgco2e": round(
            max(0, prediction - radius), 4
        ),
        "upper_kgco2e": round(
            prediction + radius, 4
        ),
        "interval_target_coverage": 0.90,
        "simulated": True,
        "independently_verified": False,
        "human_review_required": True,
    }
