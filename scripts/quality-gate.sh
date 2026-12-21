#!/usr/bin/env bash

set -euo pipefail
umask 077

cd "$(dirname "${BASH_SOURCE[0]}")/.."

SEC="${SECURITY_ENV:-$HOME/.local/share/veridian/security-venv}"
REPORT="${QUALITY_REPORT_DIR:-$HOME/.local/state/veridian/quality/$(date +%Y%m%d-%H%M%S)}"
IMAGE="${QUALITY_IMAGE:-veridian-backend:quality}"

mkdir -p "$REPORT"

echo "=== carbon-assurance QUALITY GATE ==="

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

python3 - requirements.lock "$REPORT/candidate.lock" <<'LOCK_CHECK'
import re
import sys
from pathlib import Path

def read_lock(path):
    packages = {}

    for line in Path(path).read_text().splitlines():
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        match = re.fullmatch(
            r"([A-Za-z0-9_.-]+)==([^\\s]+)", line
        )

        if not match:
            raise SystemExit(
                f"Unsupported dependency entry: {line}"
            )

        name, version = match.groups()
        name = re.sub(r"[-_.]+", "-", name).lower()

        if name in packages:
            raise SystemExit(f"Duplicate dependency: {name}")

        packages[name] = version

    return packages

expected = read_lock(sys.argv[1])
actual = read_lock(sys.argv[2])

missing = sorted(expected.keys() - actual.keys())
extra = sorted(actual.keys() - expected.keys())

changed = {
    name: (expected[name], actual[name])
    for name in sorted(expected.keys() & actual.keys())
    if expected[name] != actual[name]
}

if missing or extra or changed:
    print("Missing packages:", missing)
    print("Unexpected packages:", extra)
    print("Version mismatches:", changed)
    raise SystemExit(1)

print(f"PASS: All {len(expected)} pinned dependencies match")
LOCK_CHECK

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
