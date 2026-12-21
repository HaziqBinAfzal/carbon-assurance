#!/usr/bin/env bash
set -euo pipefail
umask 077

cd "$(dirname "$0")/.."
ROOT="$PWD"
STATE="$HOME/.local/state/veridian"
RECOVERY="$STATE/recovery"

mkdir -p "$STATE"

echo "=== STARTING carbon-assurance ==="

docker info >/dev/null

echo "[1/5] Data collection services"
docker compose \
    -f compose.yaml \
    -f compose.override.yaml \
    -f "$RECOVERY/mqtt.restore.yaml" -f "$RECOVERY/ingestion.release.yaml" up -d

echo "[2/5] Blockchain network"
(
    cd "$HOME/carbon-fabric-runtime/fabric-samples/test-network"
    export DOCKER_SOCK=/var/run/docker.sock

    docker compose -p compose \
        -f compose/compose-test-net.yaml \
        -f compose/docker/docker-compose-test-net.yaml \
        -f compose/compose-ca.yaml \
        -f "$RECOVERY/fabric.restore.yaml" \
        -f "$ROOT/infrastructure/fabric/version.yaml" up -d
)

echo "[3/5] Blockchain gateway"
export CARBON_GATEWAY_RUNTIME="$ROOT/storage/fabric-gateway"
unset CARBON_GATEWAY_MODE

if ! pgrep -u "$(id -u)" -f "^$CARBON_GATEWAY_RUNTIME/carbon-gateway$" >/dev/null; then
    nohup "$CARBON_GATEWAY_RUNTIME/carbon-gateway" \
        > "$STATE/gateway-start.log" 2>&1 </dev/null &
    echo $! > "$CARBON_GATEWAY_RUNTIME/run/gateway.pid"
fi

echo "[4/5] Application backend"
docker start veridian-demo-postgres-persistent
docker start veridian-demo-api

curl --retry 15 --retry-all-errors --retry-delay 2 \
    --max-time 5 -fsS http://127.0.0.1:18176/ready

echo
echo "[5/5] Frontend"

if ! curl --max-time 3 -fsS http://127.0.0.1:5173/ready >/dev/null; then
    (
        cd "$ROOT/frontend"
        nohup node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort \
            > "$STATE/frontend.log" 2>&1 </dev/null &
        echo $! > "$STATE/frontend.pid"
    )
fi

curl --retry 10 --retry-all-errors --retry-delay 2 \
    --max-time 5 -fsS http://127.0.0.1:5173/ready

echo
bash "$ROOT/scripts/status.sh"

echo
echo "carbon-assurance: http://localhost:5173"
