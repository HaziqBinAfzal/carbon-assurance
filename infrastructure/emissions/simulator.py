"""Controlled electricity and fuel meter simulator."""

import json
import os
import time

from datetime import datetime, timezone

import paho.mqtt.client as mqtt

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

client.username_pw_set(
    "carbon_meter",
    os.environ["MQTT_METER_PASSWORD"],
)

client.connect("mqtt", 1883, 60)
client.loop_start()

try:
    for meter, activity, quantity, unit in [
        ("DEMO-ELECTRICITY-01", "electricity", "100", "kWh"),
        ("DEMO-DIESEL-01", "diesel", "10", "litre"),
    ]:
        payload = {
            "meter_id": meter,
            "activity": activity,
            "quantity": quantity,
            "unit": unit,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "controlled_simulator",
        }

        topic = f"carbon-assurance/telemetry/meters/{meter}"

        result = client.publish(
            topic,
            json.dumps(payload),
            qos=1,
        )

        result.wait_for_publish(timeout=15)

        if not result.is_published():
            raise RuntimeError("Telemetry publishing failed")

        print("Published:", json.dumps(payload), flush=True)

    time.sleep(1)

finally:
    client.disconnect()
    client.loop_stop()
