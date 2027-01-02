"""Authenticated MQTT ingestion worker."""

import json
import logging
import os

import paho.mqtt.client as mqtt

from app.services.emissions.telemetry import (
    load_factors,
    process_telemetry,
)
from app.services.emissions.storage import store_measurement

from app.services.emissions.journal import (
    reserve_measurement,
    mark_stored,
    pending_measurements,
)


logging.basicConfig(level=logging.INFO)

log = logging.getLogger("emissions")

factors = load_factors("/etc/carbon-assurance/factors.json")


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        log.error("MQTT connection rejected: %s", reason_code)
        return

    client.subscribe(
        "carbon-assurance/telemetry/meters/+",
        qos=1,
    )

    log.info("MQTT ingestion connected")


def on_message(client, userdata, message):
    try:
        payload = json.loads(message.payload)

        if not isinstance(payload, dict):
            raise ValueError("Telemetry must be a JSON object")

        if not isinstance(payload.get("timestamp"), str):
            raise ValueError("Invalid timestamp type")


        record = process_telemetry(payload, factors)

        if message.topic.rsplit("/", 1)[-1] != record["meter_id"]:
            raise ValueError("Meter topic mismatch")

    except (ValueError, TypeError, KeyError, ArithmeticError):
        log.warning("Rejected invalid telemetry")
        client.ack(message.mid, message.qos)
        return

    try:
        status, stored_record = reserve_measurement(record)

        if status == "conflict":
            log.warning(
                "Conflicting telemetry rejected: %s",
                record["event_id"],
            )
            client.ack(message.mid, message.qos)
            return

        if status == "duplicate":
            log.info(
                "Duplicate telemetry ignored: %s",
                record["event_id"],
            )
            client.ack(message.mid, message.qos)
            return

        store_measurement(stored_record)
        mark_stored(record["event_id"])

    except Exception:
        log.exception("Storage failed; terminating for retry")
        os._exit(1)

    client.ack(message.mid, message.qos)

    log.info(
        "Stored event=%s scope=%s kg_co2e=%s",
        record["event_id"],
        record["scope"],
        record["kg_co2e"],
    )


def recover_pending():
    recovered = 0

    while True:
        records = pending_measurements()

        if not records:
            break

        for row in records:
            store_measurement(row["measurement"])
            mark_stored(row["event_id"])
            recovered += 1

    log.info("Recovered %s pending measurements", recovered)


recover_pending()


client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id="carbon-emissions-ingestion",
    clean_session=False,
    protocol=mqtt.MQTTv311,
    manual_ack=True,
)

client.username_pw_set(
    os.environ["MQTT_USERNAME"],
    os.environ["MQTT_PASSWORD"],
)

client.on_connect = on_connect
client.on_message = on_message

client.reconnect_delay_set(1, 30)
client.connect("mqtt", 1883, 60)
client.loop_forever()
