#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

echo "===== CONFIGURATION ====="

python3 - <<'PY'
from pathlib import Path
import secrets
import os

path = Path(".env")

os.umask(0o077)

if not path.exists():
    path.touch(mode=0o600)

existing = path.read_text()

values = dict(
    line.split("=", 1)
    for line in existing.splitlines()
    if "=" in line and not line.startswith("#")
)

with path.open("a") as file:
    for key in ("POSTGRES_PASSWORD", "APP_DB_PASSWORD"):
        if key not in values:
            file.write(
                f"\n{key}={secrets.token_hex(32)}\n"
            )
        elif not values[key]:
            raise SystemExit(f"Empty configuration value: {key}")

path.chmod(0o600)

print("[PASS] Environment configured")
PY

docker compose config --quiet

echo "===== DATABASE STARTUP ====="

docker compose up -d --wait --wait-timeout 120 postgres

echo "===== DATABASE SECURITY ====="

bash scripts/provision-database.sh

echo "===== DATABASE MIGRATIONS ====="

bash scripts/migrate-database.sh

echo "===== BACKEND DEPLOYMENT ====="

docker compose up -d --build --wait --wait-timeout 120 backend

echo "===== READINESS ====="

curl -fsS http://127.0.0.1:18081/ready
echo

docker compose ps

echo "[PASS] Carbon Assurance deployment completed"
