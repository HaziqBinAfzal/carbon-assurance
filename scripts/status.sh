#!/usr/bin/env bash
set -uo pipefail

cd "$(dirname "$0")/.."

failed=0

check_http() {
    if curl --max-time 5 -fsS "$2" >/dev/null; then
        printf "%-25s ONLINE\n" "$1"
    else
        printf "%-25s OFFLINE\n" "$1"
        failed=1
    fi
}

echo "========================================"
echo " carbon-assurance | SYSTEM STATUS"
echo "========================================"

check_http "Frontend" http://127.0.0.1:5173/
check_http "Backend" http://127.0.0.1:18176/ready
check_http "Frontend API proxy" http://127.0.0.1:5173/ready
check_http "Collection backend" http://127.0.0.1:18175/ready

if docker exec veridian-demo-api python -c \
    'from app.services.intelligence.ledger_adapter import inspect_carbon_credit; assert inspect_carbon_credit("CARBON-VERIFIED-001")["peer_consistency"] == "matched"' \
    >/dev/null 2>&1; then
    printf "%-25s ONLINE\n" "Blockchain verification"
else
    printf "%-25s OFFLINE\n" "Blockchain verification"
    failed=1
fi

echo
echo "=== CONTAINERS ==="
docker ps --format 'table {{.Names}}\t{{.Status}}'

echo
if [ "$failed" -eq 0 ]; then
    echo "carbon-assurance: CORE CHECKS PASSED"
else
    echo "carbon-assurance: ATTENTION REQUIRED"
fi

exit "$failed"
