"""Train a controlled transportation emissions regression model."""

import json
import hashlib
from pathlib import Path

import numpy as np
import tensorflow as tf

SEED = 42

tf.keras.utils.set_random_seed(SEED)

rng = np.random.default_rng(SEED)

# Synthetic examination dataset.
# These values are not official transport emission factors.

distance = rng.uniform(10, 2000, 5000)
weight = rng.uniform(0.1, 25, 5000)
intensity = rng.uniform(0.05, 0.2, 5000)

features = np.column_stack([
    distance,
    weight,
    intensity,
]).astype("float32")

targets = (
    distance * weight * intensity
).astype("float32")

indices = rng.permutation(len(features))

train, validation, test = np.split(
    indices, [3500, 4250]
)

normalizer = tf.keras.layers.Normalization()
normalizer.adapt(features[train])

scale = float(np.mean(targets[train]))

model = tf.keras.Sequential([
    tf.keras.Input(shape=(3,)),
    normalizer,
    tf.keras.layers.Dense(64, activation="relu"),
    tf.keras.layers.Dense(64, activation="relu"),
    tf.keras.layers.Dense(32, activation="relu"),
    tf.keras.layers.Dense(1, activation="softplus"),
    tf.keras.layers.Rescaling(scale),
])

model.compile(
    optimizer=tf.keras.optimizers.Adam(0.001),
    loss="mse",
    metrics=["mae"],
)

history = model.fit(
    features[train],
    targets[train],
    validation_data=(
        features[validation],
        targets[validation],
    ),
    epochs=150,
    batch_size=64,
    callbacks=[
        tf.keras.callbacks.EarlyStopping(
            monitor="val_loss",
            patience=15,
            restore_best_weights=True,
        )
    ],
    verbose=2,
)

predicted = model.predict(
    features[test], verbose=0
).reshape(-1)

actual = targets[test]
errors = predicted - actual

mae = float(np.mean(np.abs(errors)))
rmse = float(np.sqrt(np.mean(errors ** 2)))

r2 = float(
    1 - np.sum(errors ** 2)
    / np.sum((actual - actual.mean()) ** 2)
)

assert np.isfinite([mae, rmse, r2]).all()

output = Path("/models")
output.mkdir(parents=True, exist_ok=True)

model_path = output / "scope3.keras"

model.save(model_path)

metadata = {
    "model": "scope3-transport-regression",
    "framework": "TensorFlow",
    "framework_version": tf.__version__,
    "dataset_type": "synthetic_controlled_demonstration",
    "dataset_size": len(features),
    "training_samples": len(train),
    "validation_samples": len(validation),
    "test_samples": len(test),
    "features": [
        "distance_km",
        "cargo_tonnes",
        "kg_co2e_per_tonne_km",
    ],
    "feature_ranges": {
        "distance_km": [10, 2000],
        "cargo_tonnes": [0.1, 25],
        "kg_co2e_per_tonne_km": [0.05, 0.2],
    },
    "target": "kg_co2e",
    "epochs_completed": len(history.history["loss"]),
    "mae_kg_co2e": mae,
    "rmse_kg_co2e": rmse,
    "r_squared": r2,
    "model_sha256": hashlib.sha256(
        model_path.read_bytes()
    ).hexdigest(),
    "regulatory_validated": False,
    "limitations": [
        "Synthetic training data",
        "Transportation category only",
        "No independent real-world validation",
        "Deterministic calculation is preferred when all inputs are known",
    ],
}

(output / "scope3-metadata.json").write_text(
    json.dumps(metadata, indent=2)
)

print(json.dumps(metadata, indent=2))

print("[PASS] TensorFlow training completed")
print("[PASS] Held-out model evaluation completed")
print("[PASS] Model and provenance metadata saved")
