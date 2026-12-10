import json
import logging
import os
import random
import signal
import threading
import uuid

from datetime import datetime, timezone
from decimal import Decimal

import paho.mqtt.client as mqtt


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("industrial-meter")

STOP = threading.Event()
CONNECTED = threading.Event()

METER_TYPE = os.environ["METER_TYPE"]
INTERVAL = int(os.environ.get("READING_INTERVAL", "10"))

if INTERVAL < 1:
    raise ValueError("Invalid reading interval")

CONFIG = {
    "electricity": {
        "meter_id": "ELECTRICITY-001",
        "username": "electricity_meter",
        "password_env": "MQTT_ELECTRICITY_PASSWORD",
        "topic": "carbon/apex/electricity",
        "activity_type": "electricity",
        "scope": 2,
        "average_kw": 1700,
    },
    "natural-gas": {
        "meter_id": "FUEL-001",
        "username": "gas_meter",
        "password_env": "MQTT_GAS_PASSWORD",
        "topic": "carbon/apex/natural-gas",
        "activity_type": "natural_gas",
        "scope": 1,
        "average_kw": 820,
    },
}

config = CONFIG[METER_TYPE]


def stop_handler(signum, frame):
    STOP.set()


signal.signal(signal.SIGTERM, stop_handler)
signal.signal(signal.SIGINT, stop_handler)


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        CONNECTED.clear()

        logger.error(
            "Broker rejected connection: %s",
            reason_code,
        )
        return

    CONNECTED.set()

    logger.info(
        "Connected | meter=%s",
        config["meter_id"],
    )


def on_disconnect(
    client,
    userdata,
    disconnect_flags,
    reason_code,
    properties,
):
    CONNECTED.clear()

    logger.warning(
        "Broker disconnected | reason=%s",
        reason_code,
    )


def generate_reading():
    variation = Decimal(
        str(random.uniform(0.85, 1.15))
    )

    average_kw = Decimal(str(config["average_kw"]))

    power_kw = average_kw * variation

    quantity = (
        power_kw *
        Decimal(INTERVAL) /
        Decimal(3600)
    ).quantize(Decimal("0.0001"))

    return {
        "schema_version": "1.0",
        "event_id": str(uuid.uuid4()),
        "company_id": "APEX",
        "meter_id": config["meter_id"],
        "activity_type": config["activity_type"],
        "scope": config["scope"],
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "interval_seconds": INTERVAL,
        "quantity": str(quantity),
        "unit": "kWh",
        "simulated": True,
        "source": "industrial_meter_simulator",
    }


def main():
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=config["meter_id"],
        protocol=mqtt.MQTTv5,
    )

    client.username_pw_set(
        config["username"],
        os.environ[config["password_env"]],
    )

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect

    client.reconnect_delay_set(
        min_delay=1,
        max_delay=30,
    )

    client.max_queued_messages_set(1000)

    client.connect_async(
        host=os.environ.get("MQTT_HOST", "mosquitto"),
        port=1883,
        keepalive=30,
    )

    client.loop_start()

    pending = None

    try:
        while not STOP.is_set():

            if not CONNECTED.wait(timeout=2):
                continue

            if STOP.is_set():
                break

            if pending is None:
                pending = generate_reading()

            result = client.publish(
                config["topic"],
                json.dumps(pending),
                qos=1,
                retain=False,
            )

            try:
                result.wait_for_publish(timeout=10)

                if not result.is_published():
                    raise RuntimeError(
                        "Publish confirmation unavailable"
                    )

                logger.info(
                    "Published | meter=%s | event=%s | quantity=%s kWh",
                    pending["meter_id"],
                    pending["event_id"],
                    pending["quantity"],
                )

                pending = None

            except (RuntimeError, ValueError) as error:
                logger.warning(
                    "Delivery pending | event=%s | reason=%s",
                    pending["event_id"],
                    error,
                )

            STOP.wait(INTERVAL)

    finally:
        client.disconnect()
        client.loop_stop()

        logger.info("Meter simulator stopped")


if __name__ == "__main__":
    main()
