"""Authenticated ESG screening and benchmarking endpoints."""

import json

from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

from app.core.authorization import require_roles
from app.api.audit import connection, authorized_evidence
from app.services.audit.integrity import verify_integrity
from app.services.esg.analysis import analyze_report, benchmark


router = APIRouter(
    prefix="/api/esg",
    tags=["ESG Intelligence"],
)

administrator = require_roles("administrator")


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: UUID
    report_text: str = Field(min_length=1, max_length=100000)


class BenchmarkRecord(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )

    sector: str = Field(min_length=1, max_length=100)
    period: str = Field(min_length=1, max_length=100)
    activity_unit: str = Field(min_length=1, max_length=100)
    scope: Literal[1, 2, 3]

    emissions_kg: float = Field(ge=0, le=1e15)
    activity: float = Field(gt=0, le=1e15)


class BenchmarkRequest(BaseModel):
    company: BenchmarkRecord
    peers: list[BenchmarkRecord] = Field(
        min_length=3,
        max_length=1000,
    )


@router.post("/claims/analyze")
def analyze(payload: ReportRequest, actor=Depends(administrator)):
    with connection() as conn:
        evidence = authorized_evidence(
            conn,
            payload.evidence_id,
            actor,
        )

        raw = bytes(evidence["content"])

        if not verify_integrity(raw, evidence["sha256"]):
            raise HTTPException(409, "Evidence integrity failed")

        if evidence["source"] != "influxdb_collection":
            raise HTTPException(
                422,
                "Expected collected emissions evidence",
            )

        document = json.loads(raw)

        totals = {}

        for row in document["measurements"]:
            scope = str(row["scope"])

            totals[scope] = (
                totals.get(scope, Decimal("0"))
                + Decimal(row["kg_co2e"])
            )

        references = {
            key: float(value)
            for key, value in totals.items()
        }

        result = analyze_report(
            payload.report_text,
            references,
            use_nlp=True,
        )

        return {
            **result,
            "evidence_id": str(payload.evidence_id),
            "evidence_sha256": evidence["sha256"],
            "evidence_integrity_verified": True,
            "reference_emissions": references,
            "reference_window_hours": document["hours"],
            "boundary_alignment_verified": False,
            "demonstration_only": True,
        }


@router.post("/benchmark")
def compare(payload: BenchmarkRequest, actor=Depends(administrator)):
    try:
        return benchmark(
            payload.company.model_dump(),
            [peer.model_dump() for peer in payload.peers],
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
