#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$PWD"
STATE="$HOME/.local/state/veridian"
RECOVERY="$STATE/recovery"

echo "=== STOPPING carbon-assurance ==="


echo "[0/4] Frontend"

if [ -f "$STATE/frontend.pid" ]; then
    PID=$(cat "$STATE/frontend.pid")

    if [[ "$PID" =~ ^[0-9]+$ ]] &&
       [ "$(readlink -f "/proc/$PID/cwd" 2>/dev/null || true)" = "$ROOT/frontend" ] &&
       grep -aq 'node_modules/vite/bin/vite.js' "/proc/$PID/cmdline" 2>/dev/null; then
        kill -TERM "$PID"
    fi

    rm -f "$STATE/frontend.pid"
fi

echo "[1/4] Application backend"
docker stop -t 30 veridian-demo-api
docker stop -t 30 veridian-demo-postgres-persistent

echo "[2/4] Blockchain gateway"
PID_FILE="$ROOT/storage/fabric-gateway/run/gateway.pid"

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if [[ "$PID" =~ ^[0-9]+$ ]] &&
       [ "$(readlink -f "/proc/$PID/exe" 2>/dev/null || true)" = \
         "$ROOT/storage/fabric-gateway/carbon-gateway" ]; then
        kill -TERM "$PID"
    fi
fi

echo "[3/4] Blockchain network"
(
    cd "$HOME/carbon-fabric-runtime/fabric-samples/test-network"
    export DOCKER_SOCK=/var/run/docker.sock

    docker compose -p compose \
        -f compose/compose-test-net.yaml \
        -f compose/docker/docker-compose-test-net.yaml \
        -f compose/compose-ca.yaml \
        -f "$RECOVERY/fabric.restore.yaml" stop -t 30
)

echo "[4/4] Data collection services"
docker compose \
    -f compose.yaml \
    -f compose.override.yaml \
    -f "$RECOVERY/mqtt.restore.yaml" -f "$RECOVERY/ingestion.release.yaml" stop -t 30

echo "carbon-assurance: SHUTDOWN COMPLETE"
echo "Persistent data preserved."
