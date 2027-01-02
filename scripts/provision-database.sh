#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

python3 - <<'PY' | docker compose exec -T postgres \
    psql -X -U carbon -d carbon_assurance

from pathlib import Path
import re

values = dict(
    line.split("=", 1)
    for line in Path(".env").read_text().splitlines()
    if line and not line.startswith("#") and "=" in line
)

password = values["APP_DB_PASSWORD"]

if not re.fullmatch(r"[0-9a-f]{64}", password):
    raise SystemExit("Invalid application password format")

print("\\set app_password " + password)
print(Path("infrastructure/database/roles.sql").read_text())
PY

echo "[PASS] Database role provisioning completed"
