import json
import uuid

from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation


METERS = {
    "carbon/apex/electricity": {
        "meter_id": "ELECTRICITY-001",
        "activity_type": "electricity",
        "scope": 2,
        "factor_id": "ELEC-DEMO-V1",
    },
    "carbon/apex/natural-gas": {
        "meter_id": "FUEL-001",
        "activity_type": "natural_gas",
        "scope": 1,
        "factor_id": "GAS-DEMO-V1",
    },
}


def validate(topic, payload):

    if topic not in METERS:
        raise ValueError("Unknown telemetry topic")

    if len(payload) > 16384:
        raise ValueError("Payload too large")

    try:
        data = json.loads(payload)

        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")

        config = METERS[topic]

        for field in (
            "meter_id", "activity_type", "scope"
        ):
            if data.get(field) != config[field]:
                raise ValueError(f"Invalid {field}")

        if type(data["scope"]) is not int:
            raise ValueError("Scope must be an integer")

        if data.get("company_id") != "APEX":
            raise ValueError("Unknown company")

        if data.get("schema_version") != "1.0":
            raise ValueError("Unsupported schema version")

        if data.get("unit") != "kWh":
            raise ValueError("Invalid measurement unit")

        if data.get("simulated") is not True:
            raise ValueError("Simulation flag required")

        if data.get("source") != "industrial_meter_simulator":
            raise ValueError("Unknown data source")

        event_id = str(uuid.UUID(data["event_id"]))

        timestamp = datetime.fromisoformat(
            data["timestamp"]
        )

        if timestamp.tzinfo is None:
            raise ValueError("Timestamp must include timezone")

        timestamp = timestamp.astimezone(timezone.utc)

        now = datetime.now(timezone.utc)

        if timestamp > now + timedelta(seconds=60):
            raise ValueError("Timestamp is in the future")

        if timestamp < datetime(
            2026, 12, 1, tzinfo=timezone.utc
        ):
            raise ValueError(
                "Historical demonstration periods are protected"
            )

        interval = data["interval_seconds"]

        if type(interval) is not int or not 1 <= interval <= 3600:
            raise ValueError("Invalid reading interval")

        quantity = Decimal(str(data["quantity"]))

        if not quantity.is_finite():
            raise ValueError("Quantity must be finite")

        if quantity < 0 or quantity > 100000:
            raise ValueError("Quantity outside accepted range")

        if quantity != quantity.quantize(Decimal("0.0001")):
            raise ValueError("Unsupported quantity precision")

        return {
            "event_id": event_id,
            "timestamp": timestamp,
            "quantity": quantity,
            "factor_id": config["factor_id"],
            "data": data,
        }

    except (
        KeyError,
        TypeError,
        InvalidOperation,
        OverflowError,
        AttributeError,
    ) as error:
        raise ValueError("Invalid telemetry structure") from error
