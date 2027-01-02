"""TensorFlow ESG reporting anomaly inference."""

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import tensorflow as tf

root = Path("/models")
path = root / "esg-anomaly.keras"

metadata = json.loads(
    (root / "esg-anomaly-metadata.json").read_text()
)

digest = hashlib.sha256(path.read_bytes()).hexdigest()

if digest != metadata["sha256"]:
    raise RuntimeError("Anomaly model integrity failed")

model = tf.keras.models.load_model(
    path, compile=False, safe_mode=True
)


def detect_anomaly(payload):
    reference = float(payload["reference_kg_co2e"])
    reported = float(payload["reported_kg_co2e"])

    if not all(map(math.isfinite, [reference, reported])):
        raise ValueError("Non-finite emissions")

    minimum, maximum = metadata["reference_range_kg"]

    if not minimum <= reference <= maximum:
        raise ValueError("Reference outside trained range")

    if not 0 <= reported <= reference * 2:
        raise ValueError("Reported value outside supported range")

    features = np.array([[
        math.log1p(reference) / 12,
        reported / reference - 1,
    ]], dtype="float32")

    reconstructed = model(
        features, training=False
    ).numpy()

    error = float(np.mean(
        (features - reconstructed) ** 2
    ))

    if not math.isfinite(error):
        raise RuntimeError("Invalid reconstruction error")

    flagged = error > metadata["threshold"]

    return {
        "method": "tensorflow_autoencoder",
        "reference_kg_co2e": reference,
        "reported_kg_co2e": reported,
        "reconstruction_error": error,
        "threshold": metadata["threshold"],
        "anomaly_detected": flagged,
        "status": (
            "review_required" if flagged
            else "not_flagged"
        ),
        "model_sha256": digest,
        "dataset_type": metadata["dataset_type"],
        "regulatory_validated": False,
        "greenwashing_proven": False,
        "assurance_granted": False,
    }
