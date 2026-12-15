"""TensorFlow Scope 3 freight emissions estimation."""

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import tensorflow as tf
from sklearn.model_selection import train_test_split

from app.services.analytics import freight_model as fm

MODEL_ID = "scope3-freight-tensorflow-v1"


def features(records):
    return np.asarray([
        [
            row["distance_km"] / 5000,
            row["cargo_tonnes"] / 30,
            row["load_utilization"],
            *[
                float(row["transport_mode"] == mode)
                for mode in fm.MODES
            ],
        ]
        for row in records
    ], dtype=np.float32)


@lru_cache(maxsize=1)
def train_model():
    tf.keras.utils.set_random_seed(fm.SEED)

    records, targets = fm.generate_dataset()
    indices = np.arange(len(records))

    training, remaining = train_test_split(
        indices, test_size=0.30,
        random_state=fm.SEED,
    )

    calibration, testing = train_test_split(
        remaining, test_size=0.50,
        random_state=fm.SEED,
    )

    x = features(records)

    baseline = np.asarray([
        fm.conventional_estimate(row)
        for row in records
    ])

    ratios = (targets / baseline).astype(np.float32)

    model = tf.keras.Sequential([
        tf.keras.layers.Input(shape=(6,)),
        tf.keras.layers.Dense(32, activation="relu"),
        tf.keras.layers.Dense(16, activation="relu"),
        tf.keras.layers.Dense(1, activation="softplus"),
    ])

    model.compile(
        optimizer=tf.keras.optimizers.Adam(0.003),
        loss="mse",
    )

    rng = np.random.default_rng(fm.SEED)

    for _ in range(80):
        shuffled = rng.permutation(training)

        for start in range(0, len(shuffled), 64):
            batch = shuffled[start:start + 64]
            model.train_on_batch(x[batch], ratios[batch])

    predictions = (
        model(x, training=False).numpy().reshape(-1)
        * baseline
    )

    residuals = np.abs(
        targets[calibration] - predictions[calibration]
    )

    rank = math.ceil((len(residuals) + 1) * 0.90)

    radius = float(
        np.sort(residuals)[min(rank, len(residuals)) - 1]
    )

    metrics = {
        "model_id": MODEL_ID,
        "algorithm": "TensorFlow Keras Dense Neural Network",
        "tensorflow_version": tf.__version__,
        "dataset_sha256": hashlib.sha256(
            json.dumps({
                "records": records,
                "targets": targets.tolist(),
            }, sort_keys=True).encode()
        ).hexdigest(),
        "synthetic_data": True,
        "dataset_size": len(records),
        "training_size": len(training),
        "calibration_size": len(calibration),
        "testing_size": len(testing),
        "random_seed": fm.SEED,
        "model_metrics": fm.evaluate(
            targets[testing], predictions[testing]
        ),
        "baseline_metrics": fm.evaluate(
            targets[testing], baseline[testing]
        ),
        "interval_target_coverage": 0.90,
        "observed_test_coverage": float(np.mean(
            np.abs(
                targets[testing] - predictions[testing]
            ) <= radius
        )),
        "interval_radius_kgco2e": radius,
        "limitations": [
            "Synthetic training labels.",
            "Illustrative emissions coefficients.",
            "Real-world accuracy not independently validated.",
        ],
    }

    return model, metrics



@lru_cache(maxsize=1)
def load_model():
    directory = Path(__file__).resolve().parents[2] / "assets" / "models"

    artifact = directory / f"{MODEL_ID}.keras"
    metadata = directory / f"{MODEL_ID}.json"

    metrics = json.loads(metadata.read_text())

    if metrics["model_id"] != MODEL_ID:
        raise RuntimeError("Model identity mismatch")

    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()

    if digest != metrics["artifact_sha256"]:
        raise RuntimeError("Model integrity verification failed")

    model = tf.keras.models.load_model(
        artifact, compile=False, safe_mode=True
    )

    return model, metrics


def estimate(row):
    fm.validate_features(row)

    model, metrics = load_model()

    baseline = fm.conventional_estimate(row)

    prediction = float(
        model(features([row]), training=False)
        .numpy().reshape(-1)[0]
    ) * baseline

    if not math.isfinite(prediction) or prediction < 0:
        raise RuntimeError("Invalid model prediction")

    radius = metrics["interval_radius_kgco2e"]

    return {
        "model_id": MODEL_ID,
        "inputs": row,
        "estimated_kgco2e": round(prediction, 4),
        "baseline_kgco2e": round(baseline, 4),
        "lower_kgco2e": round(
            max(0, prediction - radius), 4
        ),
        "upper_kgco2e": round(prediction + radius, 4),
        "interval_target_coverage": 0.90,
        "simulated": True,
        "independently_verified": False,
        "human_review_required": True,
    }
