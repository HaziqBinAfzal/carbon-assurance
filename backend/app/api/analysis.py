"""Persistent, evidence-backed ESG intelligence workflow."""

import hashlib
import json
import math

from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from psycopg.types.json import Jsonb

from app.core.authorization import require_roles
from app.api.audit import connection, authorized_evidence
from app.api.intelligence import Scope3Request, intelligence_request
from app.api.esg import BenchmarkRequest
from app.services.audit.integrity import verify_integrity
from app.services.esg.analysis import (
    analyze_report,
    benchmark,
    compare_claim,
)
from app.services.blockchain import (
    query_blockchain,
    BlockchainUnavailable,
    BlockchainQueryFailed,
)


router = APIRouter(
    prefix="/api/intelligence/analyses",
    tags=["Intelligence"],
)

administrator = require_roles("administrator")


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: UUID
    report_text: str = Field(min_length=1, max_length=100000)
    scope3: Scope3Request | None = None
    benchmark: BenchmarkRequest | None = None


def analysis_digest(record):
    document = {
        "analysis_type": record["analysis_type"],
        "evidence_id": str(record["evidence_id"]),
        "evidence_sha256": record["evidence_sha256"].strip(),
        "inputs": record["inputs"],
        "results": record["results"],
        "created_by": str(record["created_by"]),
    }

    canonical = json.dumps(
        document,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()

    return hashlib.sha256(canonical).hexdigest()


def check_anchor(evidence_id, digest):
    try:
        anchor = query_blockchain(
            "read-anchor",
            str(evidence_id),
        )
    except BlockchainQueryFailed as exc:
        raise HTTPException(
            409, "Evidence anchor could not be verified"
        ) from exc
    except BlockchainUnavailable as exc:
        raise HTTPException(
            503, "Blockchain unavailable"
        ) from exc

    if (
        anchor.get("evidence_id", "").lower() != str(evidence_id)
        or anchor.get("sha256") != digest
        or not anchor.get("transaction_id")
    ):
        raise HTTPException(409, "Blockchain integrity mismatch")

    return anchor


def reference_totals(document):
    totals = {}

    for row in document["measurements"]:
        scope = str(row["scope"])
        value = Decimal(str(row["kg_co2e"]))

        if scope not in {"1", "2", "3"}:
            raise ValueError("Invalid emissions scope")

        if not value.is_finite() or value < 0:
            raise ValueError("Invalid emissions quantity")

        totals[scope] = totals.get(scope, Decimal(0)) + value

    references = {
        key: float(value)
        for key, value in totals.items()
    }

    if not references or not all(
        math.isfinite(value)
        for value in references.values()
    ):
        raise ValueError("Invalid reference emissions")

    return references


def model_anomaly(reference, reported):
    if not 100 <= reference <= 100000 or not 0 <= reported <= reference * 2:
        comparison = compare_claim(reported, reference)
        return {
            **comparison,
            "method": "deterministic_out_of_model_range",
            "status": "review_required" if comparison["review_required"] else "not_flagged",
            "anomaly_detected": comparison["review_required"],
            "model_evaluated": False,
            "assurance_granted": False,
        }

    return intelligence_request(
        "/anomaly",
        {
            "reference_kg_co2e": reference,
            "reported_kg_co2e": reported,
        },
    )


@router.post("", status_code=201)
def create_analysis(
    payload: AnalysisRequest,
    actor=Depends(administrator),
):
    with connection() as conn:
        evidence = authorized_evidence(
            conn, payload.evidence_id, actor
        )

        raw = bytes(evidence["content"])
        digest = evidence["sha256"].strip()

        if not verify_integrity(raw, digest):
            raise HTTPException(409, "Evidence integrity failed")

        if evidence["source"] != "influxdb_collection":
            raise HTTPException(
                422, "Collected emissions evidence required"
            )

        anchor = check_anchor(payload.evidence_id, digest)

        try:
            document = json.loads(raw)
            references = reference_totals(document)

            claims = analyze_report(
                payload.report_text, references, use_nlp=True
            )

            anomalies = []

            for screened_claim in claims["claims"]:
                claim = {
                    key: screened_claim[key]
                    for key in (
                        "scope", "claimed_kg_co2e", "source_text",
                        "character_start", "character_end",
                    )
                }
                scope = str(claim["scope"])

                if scope not in references:
                    result = {
                        "status": "not_evaluated",
                        "reason": "No recorded scope reference",
                    }
                else:
                    result = model_anomaly(
                        references[scope],
                        float(claim["claimed_kg_co2e"]),
                    )

                anomalies.append({
                    "claim": claim,
                    "result": result,
                })

            scope3 = None
            scope3_anomaly = None

            if payload.scope3 is not None:
                inputs = payload.scope3.model_dump(
                    exclude_none=True
                )

                scope3 = intelligence_request(
                    "/estimate", inputs
                )

                reported = inputs.get("reported_kg_co2e")

                if reported is not None:
                    reference = scope3[
                        "deterministic_reference_kg_co2e"
                    ]

                    scope3_anomaly = model_anomaly(
                        reference, reported
                    )

            peer_comparison = None

            if payload.benchmark is not None:
                peer_comparison = benchmark(
                    payload.benchmark.company.model_dump(),
                    [
                        peer.model_dump()
                        for peer in payload.benchmark.peers
                    ],
                )

        except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
            raise HTTPException(
                422, "Invalid evidence or analysis inputs"
            ) from exc

        results = {
            "evidence_integrity_verified": True,
            "blockchain_transaction_id": anchor["transaction_id"],
            "reference_emissions_kg": references,
            "reference_window_hours": document["hours"],
            "nlp_claim_analysis": claims,
            "claim_anomalies": anomalies,
            "scope3_estimation": scope3,
            "scope3_anomaly": scope3_anomaly,
            "peer_benchmark": peer_comparison,
            "boundary_alignment_verified": False,
            "scope3_is_separate_estimate": True,
            "benchmark_independently_verified": False,
            "greenwashing_proven": False,
            "assurance_granted": False,
            "regulatory_validated": False,
            "demonstration_only": True,
        }

        record = {
            "analysis_type": "unified_esg_analysis",
            "evidence_id": payload.evidence_id,
            "evidence_sha256": digest,
            "inputs": payload.model_dump(mode="json"),
            "results": results,
            "created_by": actor["id"],
        }

        checksum = analysis_digest(record)

        saved = conn.execute(
            """
            INSERT INTO assurance.intelligence_analyses (
                evidence_id,
                evidence_sha256,
                analysis_type,
                inputs,
                results,
                analysis_sha256,
                created_by
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING *
            """,
            (
                record["evidence_id"],
                record["evidence_sha256"],
                record["analysis_type"],
                Jsonb(record["inputs"]),
                Jsonb(record["results"]),
                checksum,
                record["created_by"],
            ),
        ).fetchone()

        if analysis_digest(saved) != checksum:
            raise HTTPException(500, "Analysis persistence failed")

        return {
            **saved,
            "analysis_integrity_verified": True,
        }


@router.get("")
def list_analyses(actor=Depends(administrator)):
    with connection() as conn:
        return conn.execute(
            """
            SELECT
                id,
                evidence_id,
                analysis_type,
                analysis_sha256,
                created_at,
                created_by
            FROM assurance.intelligence_analyses
            ORDER BY created_at DESC
            LIMIT 100
            """
        ).fetchall()


@router.get("/{analysis_id}")
def read_analysis(
    analysis_id: UUID,
    actor=Depends(administrator),
):
    with connection() as conn:
        record = conn.execute(
            """
            SELECT *
            FROM assurance.intelligence_analyses
            WHERE id = %s
            """,
            (analysis_id,),
        ).fetchone()

        if record is None:
            raise HTTPException(404, "Analysis not found")

        authorized_evidence(
            conn, record["evidence_id"], actor
        )

        if analysis_digest(record) != record["analysis_sha256"].strip():
            raise HTTPException(409, "Analysis integrity failed")

        return {
            **record,
            "analysis_integrity_verified": True,
        }
