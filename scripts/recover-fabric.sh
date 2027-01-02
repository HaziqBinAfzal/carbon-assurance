#!/usr/bin/env bash
set -euo pipefail
# Never create or delete containers, volumes, channels, certificates or ledger data.
for name in ca_orderer orderer.example.com peer0.org1.example.com peer0.org2.example.com; do
  docker container inspect "$name" >/dev/null
 done
for name in ca_orderer orderer.example.com peer0.org1.example.com peer0.org2.example.com; do
  if [[ $(docker inspect -f '{{.State.Running}}' "$name") != true ]]; then docker start "$name"; fi
 done
for name in peer0.org1.example.com peer0.org2.example.com; do
  ready=0
  for attempt in $(seq 1 30); do
    if docker exec "$name" peer channel getinfo -c carbon-assurance; then ready=1; break; fi
    sleep 2
  done
  [[ $ready == 1 ]] || { echo "Channel query failed: $name" >&2; exit 1; }
done
echo 'Peer channel queries passed. Transaction acceptance remains required.'
