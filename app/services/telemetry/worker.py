import logging
import os
import signal
import threading

import paho.mqtt.client as mqtt

from app.services.telemetry.repository import ingest
from app.services.telemetry.influx_delivery import deliver_batch


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("telemetry-worker")

STOP = threading.Event()


def on_connect(client, userdata, flags, reason_code, properties):

    if reason_code.is_failure:
        logger.error("MQTT connection rejected")
        return

    client.subscribe("carbon/apex/+", qos=1)

    logger.info("MQTT telemetry subscription requested")


def on_message(client, userdata, message):

    try:
        result = ingest(
            message.topic,
            message.payload,
        )

        logger.info(
            "Telemetry | topic=%s | result=%s",
            message.topic,
            result,
        )

        client.ack(message.mid, message.qos)

    except Exception:
        logger.exception(
            "Database ingestion failed; restarting worker for replay"
        )

        # Do not acknowledge uncommitted messages.
        os._exit(1)


def delivery_loop():

    while not STOP.is_set():

        try:
            count = deliver_batch()

            if count:
                logger.info(
                    "InfluxDB synchronized | events=%s",
                    count,
                )

        except Exception:
            logger.exception(
                "InfluxDB unavailable; persistent queue retained"
            )

        STOP.wait(3)


def main():

    signal.signal(
        signal.SIGTERM,
        lambda *_: STOP.set()
    )

    signal.signal(
        signal.SIGINT,
        lambda *_: STOP.set()
    )

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="carbon-ingestion-worker",
        protocol=mqtt.MQTTv311,
        clean_session=False,
        manual_ack=True,
    )

    client.username_pw_set(
        "ingestion_worker",
        os.environ["MQTT_INGESTION_PASSWORD"],
    )

    client.on_connect = on_connect
    client.on_message = on_message

    client.reconnect_delay_set(1, 30)

    client.connect_async(
        "mosquitto",
        1883,
        keepalive=30,
    )

    client.loop_start()

    delivery = threading.Thread(
        target=delivery_loop,
        daemon=True,
    )

    delivery.start()

    try:
        STOP.wait()

    finally:
        client.disconnect()
        client.loop_stop()
        delivery.join(timeout=15)


if __name__ == "__main__":
    main()
