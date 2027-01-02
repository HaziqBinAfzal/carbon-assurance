"""Train an ESG reporting anomaly autoencoder."""

import json
import hashlib
from pathlib import Path

import numpy as np
import tensorflow as tf

tf.keras.utils.set_random_seed(42)
rng = np.random.default_rng(42)

def generate(count, anomalous=False):
    reference = rng.uniform(100, 100000, count)

    if anomalous:
        deviation = (
            rng.uniform(0.2, 0.6, count)
            * rng.choice([-1, 1], count)
        )
    else:
        deviation = rng.normal(0, 0.025, count)

    reported = reference * (1 + deviation)

    return np.column_stack([
        np.log1p(reference) / 12,
        reported / reference - 1,
    ]).astype("float32")

training = generate(4000)
validation = generate(1000)
normal_test = generate(1000)
anomaly_test = generate(1000, True)

model = tf.keras.Sequential([
    tf.keras.Input(shape=(2,)),
    tf.keras.layers.Dense(8, activation="relu"),
    tf.keras.layers.Dense(1, activation="linear"),
    tf.keras.layers.Dense(8, activation="relu"),
    tf.keras.layers.Dense(2),
])

model.compile(
    optimizer="adam",
    loss="mse",
)

history = model.fit(
    training,
    training,
    validation_data=(validation, validation),
    epochs=80,
    batch_size=64,
    callbacks=[
        tf.keras.callbacks.EarlyStopping(
            patience=8,
            restore_best_weights=True,
        )
    ],
    verbose=2,
)

def errors(data):
    reconstructed = model.predict(data, verbose=0)
    return np.mean((data - reconstructed) ** 2, axis=1)

threshold = float(
    np.quantile(errors(validation), 0.99)
)

normal_errors = errors(normal_test)
anomaly_errors = errors(anomaly_test)

tp = int(np.sum(anomaly_errors > threshold))
fn = len(anomaly_test) - tp
fp = int(np.sum(normal_errors > threshold))
tn = len(normal_test) - fp

precision = tp / (tp + fp) if tp + fp else 0
recall = tp / (tp + fn)

output = Path("/models")
path = output / "esg-anomaly.keras"

model.save(path)

metadata = {
    "model": "esg-reporting-autoencoder",
    "framework": tf.__version__,
    "dataset_type": "synthetic_controlled_demonstration",
    "training_samples": len(training),
    "validation_samples": len(validation),
    "test_samples": len(normal_test) + len(anomaly_test),
    "threshold": threshold,
    "threshold_calibration": "99th percentile of validation errors",
    "reference_range_kg": [100, 100000],
    "true_positives": tp,
    "true_negatives": tn,
    "false_positives": fp,
    "false_negatives": fn,
    "precision": precision,
    "recall": recall,
    "accuracy": (tp + tn) / 2000,
    "epochs_completed": len(history.history["loss"]),
    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    "regulatory_validated": False,
}

(output / "esg-anomaly-metadata.json").write_text(
    json.dumps(metadata, indent=2)
)

print(json.dumps(metadata, indent=2))

print("[PASS] ESG autoencoder trained and evaluated")
