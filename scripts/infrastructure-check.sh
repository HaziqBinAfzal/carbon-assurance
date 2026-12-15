#!/usr/bin/env bash

set -euo pipefail

echo "===== POSTGRESQL ====="

docker exec carbon-assurance-postgres-1 pg_isready
docker exec veridian-demo-postgres-persistent pg_isready

echo "===== INFLUXDB ====="

docker exec carbon-assurance-influxdb-1 \
    influx ping --host http://127.0.0.1:8086

echo "===== MQTT BROKER CONNECTIVITY ====="

docker exec carbon-assurance-mosquitto-1 \
    sh -c 'kill -0 1'

docker exec carbon-assurance-ingestion-worker-1 python -c '
import socket

with socket.create_connection(
    ("mosquitto", 1883),
    timeout=5,
):
    print("MQTT ingestion network connectivity: PASS")
'

echo "===== COLLECTION WORKERS ====="

for service in \
    ingestion-worker \
    electricity-meter \
    gas-meter \
    anomaly-worker \
    esg-worker
do
    NAME="carbon-assurance-${service}-1"

    test "$(docker inspect \
        --format '{{.State.Running}}' "$NAME")" = true

    echo "$service: RUNNING"
done

echo "===== FABRIC INFRASTRUCTURE ====="

for service in \
    peer0.org1.example.com \
    peer0.org2.example.com \
    orderer.example.com
do
    test "$(docker inspect \
        --format '{{.State.Running}}' "$service")" = true

    echo "$service: RUNNING"
done

echo "===== COLLECTION DATA ACCESS ====="

docker exec -i veridian-demo-api python - <<'PY'
from app.api.control_center import overview

result = overview(user={"role": "sustainability"})

assert isinstance(result, dict)
assert result.get("simulated") is True

print("Collection overview query: PASS")
print("Simulation boundary preserved: PASS")
PY

echo "===== RUNTIME SECURITY ====="

docker inspect veridian-demo-api \
    --format '{{json .HostConfig}}' |
python3 -c '
import json, sys

data = json.load(sys.stdin)

assert not data["Privileged"]
assert "ALL" in data["CapDrop"]
assert any(
    value.startswith("no-new-privileges")
    for value in data["SecurityOpt"]
)

print("Privileged execution disabled: PASS")
print("Linux capabilities dropped: PASS")
print("Privilege escalation restricted: PASS")
'

docker exec veridian-demo-api python -c '
import os
from pathlib import Path

assert os.getuid() != 0
assert not Path("/run/audit-signing/private.pem").exists()

print("Non-root runtime: PASS")
print("Private signing key isolation: PASS")
'

echo "===== INFRASTRUCTURE VALIDATION PASSED ====="
