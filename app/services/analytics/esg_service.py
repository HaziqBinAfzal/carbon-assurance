import hashlib
import json

from decimal import Decimal

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect
from app.services.analytics.esg_model import (
    MODEL_ID,
    train_model,
    classify,
)


def register_model():

    _, metrics = train_model()

    with connect() as connection:

        connection.execute("""
            INSERT INTO ml_models
                (id, model_type, metrics)
            VALUES (%s, %s, %s)
            ON CONFLICT (id) DO NOTHING
        """, (
            MODEL_ID,
            "esg_inconsistency_classification",
            Jsonb(metrics),
        ))

        existing = connection.execute("""
            SELECT metrics
            FROM ml_models
            WHERE id = %s
        """, (MODEL_ID,)).fetchone()[0]

        if existing != metrics:
            raise RuntimeError("ESG model version conflict")

    return metrics


def scope_evidence(cursor, period_id, scope):

    cursor.execute("""
        SELECT
            a.id,
            a.quantity,
            a.source,
            a.simulated,
            f.id AS factor_id,
            f.version AS factor_version,
            f.kg_co2e_per_unit,
            a.quantity * f.kg_co2e_per_unit / 1000
                AS emissions_tco2e
        FROM activity_records a
        JOIN emission_factors f
            ON a.factor_id = f.id
        WHERE a.period_id = %s
        AND f.scope = %s
        ORDER BY a.id
    """, (period_id, scope))

    return cursor.fetchall()


def total(records):

    return sum(
        (row["emissions_tco2e"] for row in records),
        Decimal("0")
    )


def json_safe(value):

    return json.loads(
        json.dumps(value, default=str)
    )


def assess_claim(cursor, claim):

    current = scope_evidence(
        cursor, claim["period_id"], claim["scope"]
    )

    baseline = scope_evidence(
        cursor,
        claim["baseline_period_id"],
        claim["scope"],
    )

    current_total = total(current)
    baseline_total = total(baseline)

    evidence = {
        "claim": json_safe(claim),
        "current_records": json_safe(current),
        "baseline_records": json_safe(baseline),
        "current_tco2e": str(current_total),
        "baseline_tco2e": str(baseline_total),
        "simulation": True,
    }

    coverage = (
        int(bool(current)) + int(bool(baseline))
    ) / 2

    evidence["evidence_coverage_definition"] = (
        "Presence of current and baseline records for "
        "the claimed scope; not a completeness audit."
    )

    if not current or not baseline or baseline_total <= 0:

        result = {
            "model_id": MODEL_ID,
            "classification": "insufficient_evidence",
            "risk_score": None,
            "human_review_required": True,
        }

    elif (
        claim["company_id"]
        != claim["baseline_company_id"]
    ):

        result = {
            "model_id": MODEL_ID,
            "classification": "incompatible_baseline",
            "risk_score": None,
            "human_review_required": True,
        }

    else:

        claimed = float(claim["claimed_change_pct"])

        actual = float(
            (current_total - baseline_total)
            / baseline_total * 100
        )

        gap = abs(actual - claimed)

        combined = current + baseline

        estimated = sum(
            (
                row["emissions_tco2e"]
                for row in combined
                if row["source"] == "ml_freight_estimate"
            ),
            Decimal("0")
        )

        combined_total = current_total + baseline_total

        estimated_ratio = (
            float(estimated / combined_total)
            if combined_total > 0 else 0.0
        )

        inputs = {
            "claimed_change_pct": claimed,
            "actual_change_pct": actual,
            "discrepancy_pp": gap,
            "evidence_coverage": coverage,
            "estimated_data_ratio": estimated_ratio,
            "independent_assurance": 0,
        }

        result = classify(inputs)

        result["inputs"] = inputs

        result["numerical_contradiction"] = (
            gap > 0.1
        )

        evidence["estimated_data_definition"] = (
            "Share of emissions from ML freight estimates. "
            "All underlying demonstration data is simulated."
        )

        evidence["assurance_definition"] = (
            "No independent assurance has been recorded."
        )

    result["recommendation"] = (
        "Investigate the original activity records, "
        "reporting boundaries, emission factors and "
        "claim methodology before making a determination."
    )

    canonical = json.dumps(
        evidence,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()

    fingerprint = hashlib.sha256(canonical).hexdigest()

    assessment_id = hashlib.sha256(
        (
            MODEL_ID + ":" +
            claim["id"] + ":" +
            fingerprint
        ).encode()
    ).hexdigest()

    cursor.execute("""
        INSERT INTO esg_ml_assessments (
            id, claim_id, period_id, model_id,
            evidence_hash, evidence, result
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO NOTHING
        RETURNING id
    """, (
        assessment_id,
        claim["id"],
        claim["period_id"],
        MODEL_ID,
        fingerprint,
        Jsonb(evidence),
        Jsonb(result),
    ))

    return cursor.fetchone() is not None


def assess_all():

    with connect() as connection:

        connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
        )

        with connection.cursor(row_factory=dict_row) as cursor:

            cursor.execute("""
                SELECT
                    c.*,
                    p.company_id,
                    b.company_id AS baseline_company_id
                FROM esg_claims c
                JOIN reporting_periods p
                    ON p.id = c.period_id
                JOIN reporting_periods b
                    ON b.id = c.baseline_period_id
                ORDER BY c.id
            """)

            claims = cursor.fetchall()

            created = sum(
                assess_claim(cursor, claim)
                for claim in claims
            )

            return created


if __name__ == "__main__":

    metrics = register_model()

    print(json.dumps(metrics, indent=2))

    print(
        "New assessments:",
        assess_all(),
    )
