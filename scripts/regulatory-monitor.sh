#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/carbon-assurance"

docker exec -i veridian-demo-api \
  python - < app/services/compliance/fetcher.py
