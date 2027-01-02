#!/usr/bin/env bash
set -eo pipefail

cd "$(dirname "$0")/.."

export EMISSIONS_RUNTIME="$HOME/.local/share/carbon-assurance/emissions-runtime"
export FABRIC_GATEWAY_RUNTIME="$HOME/.local/share/carbon-assurance/gateway-runtime"
export MODEL_RUNTIME="$HOME/.local/share/carbon-assurance/models"

set -a
source "$EMISSIONS_RUNTIME/emissions.env"
source "$EMISSIONS_RUNTIME/service-tokens.env"
set +a

BASE=""

for FILE in compose.yaml compose.yml docker-compose.yml docker-compose.yaml
do
    if [ -f "$FILE" ]; then
        BASE="$FILE"
        break
    fi
done

if [ -z "$BASE" ]; then
    echo "Base Compose file not found"
    exit 1
fi

export ANCHOR_RUNTIME="$HOME/.local/share/carbon-assurance/anchor-runtime"
set -a
source "$ANCHOR_RUNTIME/worker.env"
set +a

set -a
source "$EMISSIONS_RUNTIME/journal.env"
set +a

set -a
source "$HOME/.local/share/carbon-assurance/automation-runtime/worker.env"
set +a

export SIGNING_RUNTIME="$HOME/.local/share/carbon-assurance/signing-runtime"
set -a
source "$SIGNING_RUNTIME/worker.env"
set +a

exec docker compose \
    -f "$BASE" \
    -f infrastructure/blockchain/compose.gateway.yaml \
    -f infrastructure/emissions/compose.emissions.yaml \
    -f infrastructure/emissions/compose.engine.yaml \
    -f infrastructure/intelligence/compose.intelligence.yaml \
    -f infrastructure/blockchain/compose.anchor.yaml \
    -f infrastructure/automation/compose.automation.yaml \
    -f infrastructure/blockchain/compose.signer.yaml "$@"
