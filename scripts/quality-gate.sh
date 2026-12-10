#!/usr/bin/env bash

set -euo pipefail
umask 077

cd "$(dirname "${BASH_SOURCE[0]}")/.."

SEC="${SECURITY_ENV:-$HOME/.local/share/veridian/security-venv}"
REPORT="${QUALITY_REPORT_DIR:-$HOME/.local/state/veridian/quality/$(date +%Y%m%d-%H%M%S)}"
IMAGE="${QUALITY_IMAGE:-veridian-backend:quality}"

mkdir -p "$REPORT"

echo "=== VERIDIAN QUALITY GATE ==="

echo
echo "=== 1. SOURCE INTEGRITY ==="

git diff --check
git diff --cached --check

echo
echo "=== 2. CRITICAL STATIC ANALYSIS ==="

"$SEC/bin/ruff" check app tests tools \
    --select E9,F63,F7,F82

echo
echo "=== 3. APPLICATION SECURITY ==="

"$SEC/bin/bandit" \
    -r app tools \
    -ll \
    -f json \
    -o "$REPORT/bandit.json"

echo
echo "=== 4. DEPENDENCY SECURITY ==="

"$SEC/bin/pip-audit" \
    -r requirements.lock \
    --no-deps \
    --disable-pip \
    --format json \
    --output "$REPORT/dependencies.json"

echo
echo "=== 5. SOFTWARE BILL OF MATERIALS ==="

"$SEC/bin/cyclonedx-py" requirements \
    requirements.lock \
    --output-format JSON \
    --output-file "$REPORT/sbom.json"

echo
echo "=== 6. BUILD CANDIDATE ==="

docker build --tag "$IMAGE" .

echo
echo "=== 7. VERIFY DEPENDENCIES ==="

docker run --rm \
    --network none \
    --entrypoint python \
    "$IMAGE" -m pip check

docker run --rm \
    --network none \
    --entrypoint python \
    "$IMAGE" -m pip freeze \
    > "$REPORT/candidate.lock"

diff -u requirements.lock "$REPORT/candidate.lock"

echo
echo "=== 8. BACKEND UNIT TESTS ==="

docker run --rm \
    --network none \
    --cap-drop ALL \
    --security-opt no-new-privileges \
    --entrypoint python \
    "$IMAGE" \
    -m pytest tests/unit \
    -q --tb=short \
    -o cache_dir=/tmp/pytest-cache \
    | tee "$REPORT/python-tests.log"

echo
echo "=== 9. BLOCKCHAIN MODULE TESTS ==="

for module in \
    infrastructure/fabric/chaincode \
    infrastructure/fabric/gateway
do
    (
        cd "$module"
        GOTOOLCHAIN=local go test ./...
    ) 2>&1 | tee -a "$REPORT/go-tests.log"
done

echo
echo "=== QUALITY GATE PASSED ==="
echo "Reports: $REPORT"
