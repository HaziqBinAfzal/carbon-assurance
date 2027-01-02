"""Telemetry validation and deterministic event identity."""

import hashlib
import json
import re

from datetime import datetime, timezone, timedelta
from decimal import Decimal
from pathlib import Path

from app.services.emissions.calculation import (
    EmissionFactor,
    calculate_emissions,
)

IDENTIFIER = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


MAX_QUANTITY = Decimal("1000000000000")


def load_factors(path):
    raw = json.loads(Path(path).read_text())

    factors = {}

    for name, value in raw.items():
        value["kg_co2e_per_unit"] = Decimal(
            value["kg_co2e_per_unit"]
        )

        factors[name] = EmissionFactor(**value)

    return factors


def process_telemetry(payload, factors):
    if not isinstance(payload, dict):
        raise ValueError("Expected JSON object")

    required = {
        "meter_id", "activity", "quantity",
        "unit", "timestamp", "source"
    }

    if set(payload) != required:
        raise ValueError("Unexpected telemetry schema")

    meter = payload["meter_id"]

    if not isinstance(meter, str) or not IDENTIFIER.fullmatch(meter):
        raise ValueError("Invalid meter identifier")

    if payload["source"] != "controlled_simulator":
        raise ValueError("Unregistered telemetry source")

    activity = payload["activity"]

    if not isinstance(activity, str) or activity not in factors:
        raise ValueError("Unsupported activity")

    if not isinstance(payload["timestamp"], str):
        raise ValueError("Invalid timestamp type")

    quantity = payload["quantity"]

    if isinstance(quantity, bool):
        raise ValueError("Boolean quantity is invalid")

    if not isinstance(quantity, (int, float, str)):
        raise ValueError("Invalid quantity type")

    quantity = Decimal(str(quantity))

    if not quantity.is_finite():
        raise ValueError("Quantity must be finite")

    if not Decimal("0") <= quantity <= MAX_QUANTITY:
        raise ValueError("Quantity outside supported range")

    timestamp = datetime.fromisoformat(
        payload["timestamp"].replace("Z", "+00:00")
    )

    if timestamp.tzinfo is None:
        raise ValueError("Timestamp requires timezone")

    timestamp = timestamp.astimezone(timezone.utc)

    if timestamp > datetime.now(timezone.utc) + timedelta(minutes=5):
        raise ValueError("Future telemetry timestamp")

    if timestamp.timestamp() < 0:
        raise ValueError("Unsupported timestamp")

    result = calculate_emissions(
        quantity,
        payload["unit"],
        factors[activity],
    )

    identity = {
        "meter_id": meter,
        "activity": activity,
        "timestamp": timestamp.isoformat(),
    }

    event_id = hashlib.sha256(
        json.dumps(identity, sort_keys=True).encode()
    ).hexdigest()

    return {
        **identity,
        **result,
        "event_id": event_id,
        "source": payload["source"],
    }
