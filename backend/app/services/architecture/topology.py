"""Declared application topology and runtime diagnostics."""

import time
import urllib.request
from app.core.internal_http import internal_urlopen
import socket
import os

from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

from app.services.emissions.storage import query_measurements
from app.core.database import database_is_ready


NODES = [
    ("client", "Application workspace", "interface"),
    ("api", "FastAPI gateway", "application"),
    ("auth", "Identity and authorization", "security"),
    ("mqtt", "MQTT broker", "collection"),
    ("worker", "Emissions ingestion", "processing"),
    ("influx", "InfluxDB", "storage"),
    ("emissions", "Emissions calculations", "processing"),
    ("fabric", "Hyperledger Fabric", "blockchain"),
    ("gateway", "Fabric Gateway", "blockchain"),
    ("intelligence", "TensorFlow inference", "intelligence"),
    ("audit", "Evidence assurance", "security"),
    ("esg", "ESG claim screening", "intelligence"),
    ("regulatory", "Regulatory reporting", "reporting"),
    ("postgres", "PostgreSQL", "storage"),
    ("sources", "Official regulatory sources", "external"),
]

EDGES = [
    ("client", "api", "HTTP API"),
    ("api", "auth", "Session validation"),
    ("mqtt", "worker", "Telemetry"),
    ("worker", "emissions", "Validated activity"),
    ("emissions", "influx", "Measurements"),
    ("api", "influx", "Measurement queries"),
    ("api", "gateway", "Ledger queries"),
    ("gateway", "fabric", "TLS gRPC"),
    ("api", "intelligence", "Model inference"),
    ("api", "audit", "Evidence operations"),
    ("influx", "audit", "Evidence collection"),
    ("audit", "postgres", "Evidence and events"),
    ("auth", "postgres", "Identity and sessions"),
    ("api", "esg", "Claim analysis"),
    ("audit", "esg", "Evidence-backed references"),
    ("api", "regulatory", "Reporting requests"),
    ("audit", "regulatory", "Emissions evidence"),
    ("regulatory", "sources", "HTTPS monitoring"),
    ("regulatory", "postgres", "Reports and history"),
]


def database_probe():
    if not database_is_ready():
        raise RuntimeError("Database unavailable")

    return "Database query succeeded"


def influx_probe():
    rows = query_measurements(hours=24, limit=1)

    return f"Measurement query succeeded; rows: {len(rows)}"


def intelligence_probe():
    url = os.environ.get(
        "INTELLIGENCE_URL",
        "http://intelligence:8090",
    )

    with internal_urlopen(
        url + "/health", timeout=5
    ) as response:
        if response.status != 200:
            raise RuntimeError("Unexpected health response")

    return "Inference health endpoint responded"


def fabric_probe():
    endpoint = os.environ["FABRIC_PEER_ENDPOINT"]
    host, port = endpoint.rsplit(":", 1)

    with socket.create_connection(
        (host, int(port)), timeout=3
    ):
        pass

    return "Peer TCP reachable; ledger health not established"


def gateway_probe():
    path = os.environ["FABRIC_GATEWAY_BINARY"]

    if not os.path.isfile(path) or not os.access(path, os.X_OK):
        raise RuntimeError("Gateway binary unavailable")

    return "Gateway executable available"


PROBES = {
    "postgres": database_probe,
    "influx": influx_probe,
    "intelligence": intelligence_probe,
    "fabric": fabric_probe,
    "gateway": gateway_probe,
}


def run_probe(item):
    node_id, probe = item

    started = time.monotonic()

    try:
        detail = probe()
        status = "probe_passed"
    except Exception:
        detail = "Configured probe failed"
        status = "probe_failed"

    return {
        "node_id": node_id,
        "status": status,
        "detail": detail,
        "duration_ms": round(
            (time.monotonic() - started) * 1000, 2
        ),
    }


def architecture():
    with ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(
            run_probe,
            PROBES.items(),
        ))

    observations = {
        item["node_id"]: item
        for item in results
    }

    return {
        "kind": "declared_application_topology",
        "observed_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "nodes": [
            {
                "id": node_id,
                "label": label,
                "category": category,
                "observation": observations.get(
                    node_id,
                    {
                        "status": "not_probed",
                        "detail": "No dedicated runtime probe",
                    },
                ),
            }
            for node_id, label, category in NODES
        ],
        "edges": [
            {
                "id": f"{source}-{target}",
                "source": source,
                "target": target,
                "label": label,
            }
            for source, target, label in EDGES
        ],
        "execution_tracing_enabled": False,
    }
