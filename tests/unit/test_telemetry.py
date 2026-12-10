import json
import uuid

from datetime import datetime, timezone

import pytest

from app.services.telemetry.validation import validate


TOPIC = "carbon/apex/electricity"


def reading():
    return {
        "schema_version": "1.0",
        "event_id": str(uuid.uuid4()),
        "company_id": "APEX",
        "meter_id": "ELECTRICITY-001",
        "activity_type": "electricity",
        "scope": 2,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "interval_seconds": 10,
        "quantity": "4.2500",
        "unit": "kWh",
        "simulated": True,
        "source": "industrial_meter_simulator",
    }


def test_valid_reading():
    result = validate(
        TOPIC,
        json.dumps(reading()).encode()
    )

    assert result["factor_id"] == "ELEC-DEMO-V1"


@pytest.mark.parametrize("field,value", [
    ("scope", 1),
    ("meter_id", "UNKNOWN"),
    ("company_id", "UNAUTHORIZED"),
    ("quantity", "-1"),
    ("quantity", "NaN"),
    ("quantity", "Infinity"),
    ("quantity", "0.12345"),
    ("unit", "litres"),
    ("event_id", "invalid"),
    ("interval_seconds", 0),
    ("simulated", False),
    ("schema_version", "9.0"),
    ("timestamp", "2026-10-01T00:00:00+00:00"),
])
def test_invalid_readings(field, value):

    data = reading()
    data[field] = value

    with pytest.raises(ValueError):
        validate(
            TOPIC,
            json.dumps(data).encode()
        )


def test_invalid_json():
    with pytest.raises(ValueError):
        validate(TOPIC, b"invalid-json")


def test_invalid_topic():
    with pytest.raises(ValueError):
        validate(
            "unauthorized/topic",
            json.dumps(reading()).encode()
        )
