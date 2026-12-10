import os
import urllib.parse
import urllib.request

from datetime import datetime, timezone
from decimal import Decimal

from psycopg.rows import dict_row

from app.core.database import connect
from app.core.outbound_http import (
    INTERNAL_DESTINATIONS,
    open_authorized,
)


def deliver_batch(limit=100):

    with connect() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:

            cursor.execute("""
                SELECT *
                FROM telemetry_events
                WHERE influx_synced = FALSE
                ORDER BY received_at
                LIMIT %s
                FOR UPDATE SKIP LOCKED
            """, (limit,))

            records = cursor.fetchall()

            if not records:
                return 0

            lines = []

            epoch = datetime(
                1970, 1, 1, tzinfo=timezone.utc
            )

            for record in records:

                data = record["payload"]

                delta = record["event_timestamp"] - epoch

                nanoseconds = (
                    (
                        delta.days * 86400 +
                        delta.seconds
                    ) * 1000000000
                    + delta.microseconds * 1000
                )

                quantity = Decimal(str(data["quantity"]))

                line = (
                    "industrial_meter"
                    f",company=APEX"
                    f",meter={record['meter_id']}"
                    f",scope={data['scope']}"
                    f",event_id={record['event_id']}"
                    f" quantity_kwh={quantity},"
                    f"interval_seconds={data['interval_seconds']}i,"
                    "simulated=true"
                    f" {nanoseconds}"
                )

                lines.append(line)

            parameters = urllib.parse.urlencode({
                "org": os.environ["DOCKER_INFLUXDB_INIT_ORG"],
                "bucket": os.environ[
                    "DOCKER_INFLUXDB_INIT_BUCKET"
                ],
                "precision": "ns",
            })

            request = urllib.request.Request(
                "http://influxdb:8086/api/v2/write?"
                + parameters,
                data="\n".join(lines).encode(),
                headers={
                    "Authorization": "Token " + os.environ[
                        "DOCKER_INFLUXDB_INIT_ADMIN_TOKEN"
                    ],
                    "Content-Type": "text/plain; charset=utf-8",
                },
                method="POST",
            )

            with open_authorized(
                request,
                INTERNAL_DESTINATIONS,
                timeout=10,
            ) as response:
                if response.status != 204:
                    raise RuntimeError("InfluxDB write failed")

            cursor.execute("""
                UPDATE telemetry_events
                SET influx_synced = TRUE
                WHERE event_id = ANY(%s)
            """, ([
                record["event_id"]
                for record in records
            ],))

            return len(records)
