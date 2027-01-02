"""InfluxDB time-series persistence and retrieval."""

import csv
import io
import json
import os
import urllib.request
from app.core.internal_http import internal_urlopen

from datetime import datetime
from urllib.parse import urlencode


def request(path, data=None, content_type="application/json"):
    url = os.environ.get(
        "INFLUX_URL", "http://influxdb:8086"
    )

    req = urllib.request.Request(
        url + path,
        data=data,
        headers={
            "Authorization": "Token " + os.environ["INFLUX_TOKEN"],
            "Content-Type": content_type,
            "Accept": "application/csv",
        },
    )

    with internal_urlopen(req, timeout=15) as response:
        return response.read().decode()


def escape_tag(value):
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace(" ", "\\ ")
        .replace(",", "\\,")
        .replace("=", "\\=")
    )


def store_measurement(record):
    tags = {
        "meter_id": record["meter_id"],
        "activity": record["activity"],
        "scope": record["scope"],
        "source": record["source"],
        "factor_id": record["factor_id"],
    }

    tag_string = ",".join(
        f"{key}={escape_tag(value)}"
        for key, value in tags.items()
    )

    fields = {
        "quantity": float(record["quantity"]),
        "kg_co2e": float(record["kg_co2e"]),
        "tonnes_co2e": float(record["tonnes_co2e"]),
        "factor_value": float(record["factor_value"]),
        "event_id": record["event_id"],
        "unit": record["unit"],
        "factor_source": record["factor_source"],
        "factor_region": record["factor_region"],
        "factor_year": record["factor_year"],
        "demonstration": record["demonstration"],
    }

    def encode(value):
        if isinstance(value, bool):
            return str(value).lower()
        if isinstance(value, str):
            return json.dumps(value)
        if isinstance(value, int):
            return f"{value}i"
        return str(value)

    field_string = ",".join(
        f"{key}={encode(value)}"
        for key, value in fields.items()
    )

    timestamp = datetime.fromisoformat(record["timestamp"])

    epoch = datetime.fromisoformat(
        "1970-01-01T00:00:00+00:00"
    )

    delta = timestamp - epoch

    nanoseconds = (
        (delta.days * 86400 + delta.seconds) * 1000000000
        + delta.microseconds * 1000
    )

    line = (
        f"emissions,{tag_string} "
        f"{field_string} {nanoseconds}"
    )

    params = urlencode({
        "org": os.environ["INFLUX_ORG"],
        "bucket": os.environ["INFLUX_BUCKET"],
        "precision": "ns",
    })

    request(
        "/api/v2/write?" + params,
        line.encode(),
        "text/plain",
    )


def query_measurements(
    hours=24, limit=1000, *, start=None, stop=None
):
    hours = int(hours)
    limit = int(limit)

    if not 1 <= hours <= 8760:
        raise ValueError("Invalid query period")

    if not 1 <= limit <= 10000:
        raise ValueError("Invalid result limit")

    if (start is None) != (stop is None):
        raise ValueError("Both window boundaries are required")

    if start is not None:
        from datetime import timezone

        if not isinstance(start, datetime) or not isinstance(stop, datetime):
            raise ValueError("Invalid window boundaries")

        if start.utcoffset() is None or stop.utcoffset() is None:
            raise ValueError("Timezone-aware boundaries required")

        if start >= stop:
            raise ValueError("Invalid collection window")

        start = start.astimezone(timezone.utc)
        stop = stop.astimezone(timezone.utc)

        range_expression = (
            "start: time(v: "
            + json.dumps(start.isoformat())
            + "), stop: time(v: "
            + json.dumps(stop.isoformat())
            + ")"
        )
    else:
        range_expression = f"start: -{hours}h"

    bucket = json.dumps(os.environ["INFLUX_BUCKET"])

    query = f"""
from(bucket: {bucket})
  |> range({range_expression})
  |> filter(fn: (r) => r._measurement == "emissions")
  |> pivot(
      rowKey: ["_time"],
      columnKey: ["_field"],
      valueColumn: "_value"
  )
  |> group()
  |> sort(columns: ["_time"], desc: true)
  |> limit(n: {limit})
"""

    params = urlencode({"org": os.environ["INFLUX_ORG"]})

    raw = request(
        "/api/v2/query?" + params,
        json.dumps({
            "query": query,
            "type": "flux",
            "dialect": {"annotations": []},
        }).encode(),
    )

    rows = csv.DictReader(io.StringIO(raw))

    return [
        {
            key: value
            for key, value in row.items()
            if key not in ("", "result", "table", "_start", "_stop")
        }
        for row in rows
        if row.get("event_id")
    ]
