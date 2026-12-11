"""Evidence-based sustainability claim analysis."""

import csv
import hashlib
import io
import re

from decimal import Decimal
from time import perf_counter

from psycopg.rows import dict_row

from app.core.database import connect
from app.services.analytics.nlp_engine import extract_claims
from app.services.analytics.nlp_service import evaluate_claim
from app.services.analytics.esg_model import classify, train_model
from app.services.analytics.benchmark_service import assess_period

WORKFLOW_ID = "greenwashing_claim_analysis"


def validate_greenwashing_csv(raw: bytes) -> dict:
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= 65536:
        raise ValueError("Invalid evidence size")

    try:
        rows = list(csv.reader(
            io.StringIO(raw.decode("utf-8-sig"), newline=""),
            strict=True,
        ))
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("Invalid CSV") from exc

    if (
        len(rows) != 2
        or rows[0] != [
            "period_id", "baseline_period_id", "claim_text"
        ]
        or len(rows[1]) != 3
    ):
        raise ValueError("Invalid greenwashing evidence schema")

    period, baseline, claim = rows[1]

    for value in (period, baseline):
        if not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", value
        ):
            raise ValueError("Invalid reporting period")

    if period == baseline:
        raise ValueError("Baseline must differ from current period")

    if not 1 <= len(claim.strip()) <= 4000 or "\x00" in claim:
        raise ValueError("Invalid sustainability claim")

    return {
        "period_id": period,
        "baseline_period_id": baseline,
        "claim_text": claim.strip(),
    }


def execute_greenwashing_csv(raw: bytes) -> dict:
    started = perf_counter()
    request = validate_greenwashing_csv(raw)
    trace = []

    def stage(name, status, result, began):
        trace.append({
            "stage": name,
            "status": status,
            "result": result,
            "duration_ms": round(
                (perf_counter() - began) * 1000, 3
            ),
        })

    stage("schema_validation", "passed", request, started)

    period = request["period_id"]
    baseline = request["baseline_period_id"]

    began = perf_counter()
    claims = extract_claims(request["claim_text"])

    stage(
        "nlp_claim_extraction",
        "completed" if claims else "pending",
        {"claim_count": len(claims), "claims": claims},
        began,
    )

    began = perf_counter()

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
            )

            cur.execute("""
                SELECT id, company_id, start_date, end_date
                FROM reporting_periods
                WHERE id = ANY(%s)
            """, ([period, baseline],))

            periods = {
                row["id"]: row for row in cur.fetchall()
            }

            if period not in periods or baseline not in periods:
                raise ValueError("Reporting period unavailable")

            if (
                periods[period]["company_id"]
                != periods[baseline]["company_id"]
                or periods[baseline]["end_date"]
                >= periods[period]["start_date"]
            ):
                raise ValueError("Incompatible reporting baseline")

            results = [
                evaluate_claim(cur, claim, period, baseline)
                for claim in claims
            ]

    contradictions = sum(
        item["status"] == "contradicted"
        for item in results
    )

    stage(
        "claim_evidence_comparison",
        "flagged" if contradictions else "completed",
        {"contradictions": contradictions, "claims": results},
        began,
    )

    began = perf_counter()
    assessments = []

    for item in results:
        if item["status"] not in {
            "contradicted", "numerically_consistent"
        }:
            continue

        evidence = item["evidence"]
        records = (
            evidence["current_records"]
            + evidence["baseline_records"]
        )

        gross = sum(
            Decimal(str(row["emissions_tco2e"]))
            for row in records
        )

        estimated = sum(
            Decimal(str(row["emissions_tco2e"]))
            for row in records
            if row["source"] == "ml_freight_estimate"
        )

        claimed = float(item["claimed_change_pct"])
        actual = float(
            (
                Decimal(str(evidence["current_tco2e"]))
                - Decimal(str(evidence["baseline_tco2e"]))
            )
            / Decimal(str(evidence["baseline_tco2e"]))
            * 100
        )

        inputs = {
            "claimed_change_pct": claimed,
            "actual_change_pct": actual,
            "discrepancy_pp": abs(actual - claimed),
            "evidence_coverage": 1.0,
            "estimated_data_ratio": (
                float(estimated / gross) if gross > 0 else 0.0
            ),
            "independent_assurance": 0,
        }

        assessments.append({
            "claim": item["sentence"],
            "inputs": inputs,
            "assessment": classify(inputs),
        })

    metrics = train_model()[1] if assessments else None

    stage(
        "ml_inconsistency_detection",
        "completed" if assessments else "pending",
        {
            "assessments": assessments,
            "synthetic_training_data": True,
            "model_metrics": metrics,
        },
        began,
    )

    began = perf_counter()
    benchmark = assess_period(period, persist=False)

    stage(
        "industry_benchmarking",
        "completed" if benchmark["status"] == "assessed"
        else "pending",
        benchmark,
        began,
    )

    began = perf_counter()

    stage(
        "human_review",
        "pending",
        {
            "fraud_determination": False,
            "independent_assurance": "not_granted",
            "human_review_required": True,
        },
        began,
    )

    return {
        "schema_version": "veridian-greenwashing-v1",
        "workflow": WORKFLOW_ID,
        "status": (
            "discrepancy_detected" if contradictions
            else "review_required"
        ),
        **request,
        "request_sha256": hashlib.sha256(raw).hexdigest(),
        "claims": results,
        "contradictions": contradictions,
        "ml_assessments": assessments,
        "model_metrics": metrics,
        "benchmark": benchmark,
        "synthetic_training_data": True,
        "synthetic_peer_data": True,
        "fraud_determination": False,
        "independent_assurance": "not_granted",
        "regulatory_compliance": "not_determined",
        "human_review_required": True,
        "execution_trace": trace,
        "duration_ms": round(
            (perf_counter() - started) * 1000, 3
        ),
    }


def summarize_greenwashing(result: dict) -> str:
    return (
        f"Analyzed {len(result['claims'])} sustainability claims. "
        f"Numerical contradictions: {result['contradictions']}. "
        f"ML assessments: {len(result['ml_assessments'])}. "
        f"Benchmark status: {result['benchmark']['status']}. "
        "Model training and peer data are synthetic. "
        "No fraud determination or independent assurance "
        "has been made. Human review is required."
    )
