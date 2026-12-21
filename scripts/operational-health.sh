#!/usr/bin/env bash

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PASS=0
FAIL=0

check() {
    local label="$1"
    shift

    if "$@" >/dev/null 2>&1; then
        printf '[PASS] %s\n' "$label"
        PASS=$((PASS + 1))
    else
        printf '[FAIL] %s\n' "$label"
        FAIL=$((FAIL + 1))
    fi
}

running() {
    test "$(docker inspect \
        --format '{{.State.Running}}' "$1" 2>/dev/null)" = true
}

http_ready() {
    curl -fsS --max-time 10 "$1" |
        python3 -c '
import json, sys
data = json.load(sys.stdin)
assert data["status"] == "ready"
assert data["database"] == "connected"
'
}

unauthorized() {
    local code

    code="$(curl -sS --max-time 10 \
        -o /dev/null -w '%{http_code}' "$1")" || return 1

    test "$code" = "401"
}

echo "========================================"
echo "carbon-assurance / OPERATIONAL HEALTH"
date -u '+%Y-%m-%d %H:%M:%S UTC'
echo "========================================"

check "Docker engine" docker info

check "Verification API container" \
    running veridian-demo-api

check "Persistent PostgreSQL container" \
    running veridian-demo-postgres-persistent

check "PostgreSQL readiness" \
    docker exec veridian-demo-postgres-persistent pg_isready

check "Verification API readiness" \
    http_ready http://127.0.0.1:18176/ready

check "Collection API readiness" \
    http_ready http://127.0.0.1:18175/ready

check "Frontend proxy readiness" \
    http_ready http://127.0.0.1:5173/ready

check "Auditor frontend availability" \
    curl -fsS --max-time 10 \
    http://127.0.0.1:5173/auditor.html

check "Control Center authorization" \
    unauthorized \
    http://127.0.0.1:18176/api/control-center/overview

check "Auditor authorization" \
    unauthorized \
    http://127.0.0.1:18176/api/auditor/periods

check "Fabric gateway socket" \
    test -S "$ROOT/storage/fabric-gateway/run/gateway.sock"

check "Blockchain peer consistency" \
    docker exec veridian-demo-api python -c '
from app.services.intelligence.ledger_adapter import inspect_carbon_credit
assert inspect_carbon_credit(
    "CARBON-VERIFIED-001"
)["peer_consistency"] == "matched"
'

check "Local Ollama model availability" \
    bash -o pipefail -c '
curl -fsS --max-time 10 \
    http://127.0.0.1:11434/api/tags |
python3 -c "
import json, sys
data = json.load(sys.stdin)
assert any(
    m.get(\"name\") == \"qwen3.5:4b\"
    for m in data[\"models\"]
)
"
'

check "Trusted audit identity" \
    docker exec veridian-demo-api python -c '
from app.services.intelligence.assurance_workflow import load_trusted_public_key
assert load_trusted_public_key() is not None
'

check "Auditor decision storage" \
    docker exec veridian-demo-api python -c '
from app.core.database import connect
with connect() as conn:
    conn.execute("SELECT COUNT(*) FROM auditor_decisions").fetchone()
'

check "Production workspace artifact" \
    test -f "$ROOT/frontend/dist/index.html"

check "Production auditor artifact" \
    test -f "$ROOT/frontend/dist/auditor.html"

echo
echo "===== CONTAINER INVENTORY ====="

docker ps --format \
    'table {{.Names}}\t{{.Status}}\t{{.Image}}'

echo
echo "===== HEALTH SUMMARY ====="
echo "Passed: $PASS"
echo "Failed: $FAIL"
echo "Total:  $((PASS + FAIL))"

if (( FAIL > 0 )); then
    echo "Overall status: DEGRADED"
    exit 1
fi

echo "Overall status: HEALTHY"
