"""Authenticated access to the internal intelligence service."""

import json
import os
import urllib.request
from app.core.internal_http import internal_urlopen
import urllib.error

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict

from app.core.authorization import require_roles

router = APIRouter(
    prefix="/api/intelligence",
    tags=["Intelligence"],
    dependencies=[Depends(require_roles("administrator"))],
)


class Scope3Request(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )

    distance_km: float = Field(ge=10, le=2000)
    cargo_tonnes: float = Field(ge=0.1, le=25)
    kg_co2e_per_tonne_km: float = Field(ge=0.05, le=0.2)
    reported_kg_co2e: float | None = Field(
        default=None, ge=0
    )


def intelligence_request(path, payload=None):
    base = os.environ.get(
        "INTELLIGENCE_URL",
        "http://intelligence:8090",
    )

    request = urllib.request.Request(
        base + path,
        data=(
            json.dumps(payload).encode()
            if payload is not None else None
        ),
        headers={"Content-Type": "application/json"},
    )

    try:
        with internal_urlopen(
            request, timeout=30
        ) as response:
            return json.loads(response.read())

    except urllib.error.HTTPError as exc:
        if exc.code == 422:
            raise HTTPException(
                422,
                "Invalid model input",
            ) from exc

        raise HTTPException(
            502,
            "Intelligence service failed",
        ) from exc

    except (OSError, ValueError) as exc:
        raise HTTPException(
            503,
            "Intelligence service unavailable",
        ) from exc


@router.get("/health")
def health():
    return intelligence_request("/health")


@router.get("/model")
def model():
    return intelligence_request("/model")


@router.post("/scope3/estimate")
def estimate(payload: Scope3Request):
    return intelligence_request(
        "/estimate",
        payload.model_dump(exclude_none=True),
    )


class AnomalyRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )

    reference_kg_co2e: float = Field(ge=100, le=100000)
    reported_kg_co2e: float = Field(ge=0, le=200000)


@router.post("/anomaly/detect")
def anomaly(payload: AnomalyRequest):
    return intelligence_request(
        "/anomaly",
        payload.model_dump(),
    )
