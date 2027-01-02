#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

FABRIC="${FABRIC_HOME:-$HOME/.local/share/carbon-assurance/fabric/fabric-samples}"

cd "$FABRIC/test-network"

export DOCKER_SOCK="${DOCKER_SOCK:-/var/run/docker.sock}"

COMPOSE=(
    docker compose
    -f compose/compose-test-net.yaml
    -f compose/docker/docker-compose-test-net.yaml
    -f compose/compose-ca.yaml
    -f "$ROOT/blockchain/network/compose.local.yaml"
)

echo "===== VALIDATING CONFIGURATION ====="

"${COMPOSE[@]}" config --quiet

"${COMPOSE[@]}" config --format json |
python3 -c '
import json
import sys

config = json.load(sys.stdin)
services = config["services"]

expected = {
    "ca_org1": "hyperledger/fabric-ca:1.5.17",
    "ca_org2": "hyperledger/fabric-ca:1.5.17",
    "ca_orderer": "hyperledger/fabric-ca:1.5.17",
    "peer0.org1.example.com": "hyperledger/fabric-peer:2.5.17",
    "peer0.org2.example.com": "hyperledger/fabric-peer:2.5.17",
    "orderer.example.com": "hyperledger/fabric-orderer:2.5.17",
}

assert set(services) == set(expected), "Unexpected services"

for name, image in expected.items():
    service = services[name]

    assert service["image"] == image, name

    ports = service.get("ports", [])
    assert ports, f"No port configuration: {name}"

    for port in ports:
        assert port.get("host_ip") == "127.0.0.1", (
            f"Unsafe port binding: {name}"
        )

    print(f"[PASS] {name}: pinned image, localhost ports")
'

echo "===== CHECKING EXISTING IDENTITIES ====="

test -d organizations/peerOrganizations/org1.example.com
test -d organizations/peerOrganizations/org2.example.com
test -d organizations/ordererOrganizations/example.com
test -f channel-artifacts/carbon-assurance.block

echo "===== STARTING FABRIC ====="

"${COMPOSE[@]}" up -d --pull never

echo "===== CONTAINER STATUS ====="

"${COMPOSE[@]}" ps

echo "[PASS] Fabric startup command completed"
