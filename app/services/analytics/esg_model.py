import hashlib
import json

from functools import lru_cache

import numpy as np
import sklearn

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
)


MODEL_ID = "esg-inconsistency-rf-v1"
SEED = 175

FEATURES = [
    "claimed_change_pct",
    "actual_change_pct",
    "discrepancy_pp",
    "evidence_coverage",
    "estimated_data_ratio",
    "independent_assurance",
]


def generate_dataset(count=4000):

    rng = np.random.default_rng(SEED)

    records = []
    labels = []

    for _ in range(count):

        actual = rng.uniform(-45, 65)

        inconsistent = rng.random() < 0.35

        if inconsistent:
            claimed = actual - rng.uniform(8, 65)
        else:
            claimed = actual + rng.normal(0, 3)

        claimed = max(-100, claimed)

        coverage = (
            rng.uniform(0.3, 0.9)
            if inconsistent
            else rng.uniform(0.7, 1.0)
        )

        estimated_ratio = rng.uniform(0, 1)

        assurance = int(
            rng.random() < (
                0.2 if inconsistent else 0.65
            )
        )

        gap = abs(actual - claimed)

        row = [
            float(claimed),
            float(actual),
            float(gap),
            float(coverage),
            float(estimated_ratio),
            assurance,
        ]

        # Deliberate label noise prevents a perfectly
        # separable demonstration dataset.
        if rng.random() < 0.04:
            inconsistent = not inconsistent

        records.append(row)
        labels.append(int(inconsistent))

    return np.array(records), np.array(labels)


@lru_cache(maxsize=1)
def train_model():

    features, labels = generate_dataset()

    x_train, x_test, y_train, y_test = train_test_split(
        features,
        labels,
        test_size=0.25,
        random_state=SEED,
        stratify=labels,
    )

    model = RandomForestClassifier(
        n_estimators=150,
        max_depth=10,
        min_samples_leaf=5,
        random_state=SEED,
        class_weight="balanced",
        n_jobs=2,
    )

    model.fit(x_train, y_train)

    predicted = model.predict(x_test)
    scores = model.predict_proba(x_test)[:, 1]

    metrics = {
        "model_id": MODEL_ID,
        "algorithm": "RandomForestClassifier",
        "sklearn_version": sklearn.__version__,
        "synthetic_data": True,
        "dataset_size": len(features),
        "training_size": len(x_train),
        "testing_size": len(x_test),
        "random_seed": SEED,
        "dataset_sha256": hashlib.sha256(
            features.tobytes() + labels.tobytes()
        ).hexdigest(),
        "accuracy": float(
            accuracy_score(y_test, predicted)
        ),
        "precision": float(
            precision_score(
                y_test, predicted, zero_division=0
            )
        ),
        "recall": float(
            recall_score(
                y_test, predicted, zero_division=0
            )
        ),
        "f1": float(
            f1_score(
                y_test, predicted, zero_division=0
            )
        ),
        "roc_auc": float(
            roc_auc_score(y_test, scores)
        ),
        "confusion_matrix": confusion_matrix(
            y_test, predicted, labels=[0, 1]
        ).tolist(),
        "feature_importance": dict(zip(
            FEATURES,
            model.feature_importances_.tolist(),
        )),
        "limitations": [
            "Synthetic scenario labels only.",
            "Feature relationships are generated artificially.",
            "Scores are not calibrated fraud probabilities.",
            "Independent human review is required.",
        ],
    }

    return model, metrics


def classify(values):

    row = np.array(
        [float(values[name]) for name in FEATURES]
    )

    if not np.isfinite(row).all():
        raise ValueError("Non-finite model input")

    claimed, actual, gap, coverage, ratio, assurance = row

    if claimed < -100 or actual < -100:
        raise ValueError("Invalid percentage change")

    if abs(gap - abs(actual - claimed)) > 0.0001:
        raise ValueError("Inconsistent discrepancy feature")

    if not (
        0 <= coverage <= 1
        and 0 <= ratio <= 1
        and assurance in (0, 1)
    ):
        raise ValueError("Invalid reporting indicators")

    # Abstain outside the simulated training domain.
    if (
        actual < -45 or actual > 65
        or claimed > 80
        or gap > 70
        or coverage < 0.3
    ):
        return {
            "model_id": MODEL_ID,
            "classification": "outside_training_domain",
            "risk_score": None,
            "human_review_required": True,
        }

    model, _ = train_model()

    score = float(
        model.predict_proba(row.reshape(1, -1))[0, 1]
    )

    classification = (
        "high_priority" if score >= 0.75
        else "review_recommended" if score >= 0.5
        else "lower_model_priority"
    )

    return {
        "model_id": MODEL_ID,
        "classification": classification,
        "risk_score": round(score, 6),
        "human_review_required": True,
        "simulated_model": True,
        "fraud_determination": False,
        "score_definition":
            "Random Forest class score, not a calibrated "
            "probability of fraud.",
    }
