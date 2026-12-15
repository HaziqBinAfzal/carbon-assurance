#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "===== SOURCE QUALITY ====="

git diff --check
git diff --cached --check

echo "===== PRODUCTION FRONTEND ====="

(
    cd frontend
    npm run build
    test -f dist/index.html
    test -f dist/auditor.html
)

echo "===== RELEASE CANDIDATE BUILD ====="

docker build -t veridian-backend:release-candidate .

echo "===== ISOLATED UNIT REGRESSION ====="

docker run --rm \
    --network none \
    --cap-drop ALL \
    --security-opt no-new-privileges:true \
    --entrypoint python \
    veridian-backend:release-candidate \
    -m pytest tests/unit -q -p no:cacheprovider

echo "===== DEPENDENCY CONSISTENCY ====="

docker run --rm \
    --network none \
    --entrypoint python \
    veridian-backend:release-candidate \
    -m pip check

echo "===== API CONTRACT VALIDATION ====="

docker run --rm \
    --network none \
    --entrypoint python \
    veridian-backend:release-candidate \
    -c '
from app.main import app

paths = app.openapi()["paths"]

required = {
    "/api/control-center/overview",
    "/api/auditor/periods",
    "/api/auditor/periods/{period_id}/packages",
    "/api/auditor/periods/{period_id}/packages/{snapshot_id}",
    "/api/auditor/periods/{period_id}/packages/{snapshot_id}/decisions",
}

missing = required - paths.keys()
assert not missing, sorted(missing)

print("Required API contracts: PASS")
print("Registered API paths:", len(paths))
'

echo "===== LIVE OPERATIONAL VALIDATION ====="

bash scripts/operational-health.sh

echo "===== RELEASE PREFLIGHT PASSED ====="
