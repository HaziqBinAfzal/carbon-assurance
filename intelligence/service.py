from anomaly_inference import detect_anomaly
"""Internal TensorFlow inference and emissions validation service."""

import hashlib
import json
import math
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import tensorflow as tf

MODEL_PATH = Path("/models/scope3.keras")

metadata = json.loads(
    Path("/models/scope3-metadata.json").read_text()
)

model_hash = hashlib.sha256(
    MODEL_PATH.read_bytes()
).hexdigest()

if model_hash != metadata["model_sha256"]:
    raise RuntimeError("Model integrity verification failed")

model = tf.keras.models.load_model(
    MODEL_PATH,
    compile=False,
    safe_mode=True,
)

FEATURES = metadata["features"]
RANGES = metadata["feature_ranges"]


def estimate(payload):
    if not isinstance(payload, dict):
        raise ValueError("Expected JSON object")

    allowed = set(FEATURES) | {"reported_kg_co2e"}

    if set(payload) - allowed:
        raise ValueError("Unexpected input fields")

    values = []

    for feature in FEATURES:
        value = float(payload[feature])
        minimum, maximum = RANGES[feature]

        if not math.isfinite(value):
            raise ValueError(f"Invalid {feature}")

        if not minimum <= value <= maximum:
            raise ValueError(
                f"{feature} outside trained model range"
            )

        values.append(value)

    prediction = float(
        model(
            np.array([values], dtype="float32"),
            training=False,
        ).numpy()[0][0]
    )

    if not math.isfinite(prediction) or prediction < 0:
        raise RuntimeError("Invalid model prediction")

    reference = math.prod(values)

    result = {
        "scope": 3,
        "category": "transportation",
        "inputs": dict(zip(FEATURES, values)),
        "estimated_kg_co2e": round(prediction, 4),
        "estimated_tonnes_co2e": round(prediction / 1000, 6),
        "deterministic_reference_kg_co2e": round(reference, 4),
        "model_error_kg_co2e": round(
            prediction - reference, 4
        ),
        "model_sha256": model_hash,
        "dataset_type": metadata["dataset_type"],
        "regulatory_validated": False,
    }

    if "reported_kg_co2e" in payload:
        reported = float(payload["reported_kg_co2e"])

        if not math.isfinite(reported) or reported < 0:
            raise ValueError("Invalid reported emissions")

        discrepancy = reference - reported

        discrepancy_pct = discrepancy / reference * 100

        # Controlled examination threshold, not a legal standard.
        threshold_pct = 10.0

        flagged = abs(discrepancy_pct) > threshold_pct

        result["validation"] = {
            "reported_kg_co2e": reported,
            "discrepancy_kg_co2e": round(discrepancy, 4),
            "discrepancy_percent": round(discrepancy_pct, 4),
            "threshold_percent": threshold_pct,
            "threshold_type": "demonstration_policy",
            "anomaly_detected": flagged,
            "direction": (
                "underreported" if discrepancy > 0
                else "overreported" if discrepancy < 0
                else "matched"
            ),
            "status": (
                "review_required" if flagged
                else "within_demonstration_threshold"
            ),
            "assurance_granted": False,
        }

    return result


class Handler(BaseHTTPRequestHandler):

    def respond(self, status, payload):
        body = json.dumps(
            payload, allow_nan=False
        ).encode()

        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, {
                "status": "ready",
                "model_loaded": True,
                "model_integrity_verified": True,
                "model_sha256": model_hash,
                "tensorflow_version": tf.__version__,
            })

        elif self.path == "/model":
            self.respond(200, metadata)

        else:
            self.respond(404, {"error": "Not found"})

    def do_POST(self):
        if self.path not in {"/estimate", "/anomaly"}:
            self.respond(404, {"error": "Not found"})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))

            if not 0 < size <= 16384:
                raise ValueError("Invalid request size")

            payload = json.loads(self.rfile.read(size))

            result = (
                detect_anomaly(payload)
                if self.path == "/anomaly"
                else estimate(payload)
            )

            self.respond(200, result)

        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            self.respond(422, {"error": str(exc)})

        except Exception:
            self.respond(500, {"error": "Inference failed"})


print("TensorFlow model integrity verified", flush=True)

HTTPServer(
    ("0.0.0.0", 8090),
    Handler,
).serve_forever()
