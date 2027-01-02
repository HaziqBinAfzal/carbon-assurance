#!/usr/bin/env bash
# Read-only runtime probes; optional existing acceptance suites write demo data.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
PYTHON_BIN=${CARBON_TEST_PYTHON:-python3}
check() { local label=$1; shift; if "$@"; then echo "[PASS] $label"; else echo "[FAIL] $label"; fail=1; fi; }
check 'Compose configuration' bash scripts/compose-full.sh config --quiet
check 'Service inventory' bash scripts/compose-full.sh ps
check 'Backend health' curl -fsS --max-time 10 http://127.0.0.1:18081/health
printf '\n'
check 'Database readiness' curl -fsS --max-time 10 http://127.0.0.1:18081/ready
printf '\n'
check 'Fabric channel Org1' docker exec peer0.org1.example.com peer channel getinfo -c carbon-assurance
check 'Fabric channel Org2' docker exec peer0.org2.example.com peer channel getinfo -c carbon-assurance
check 'Internal ML and Qwen connectivity' bash scripts/compose-full.sh exec -T backend python -c 'from app.core.internal_http import internal_urlopen; import json; from app.services.esg.analysis import analyze_report; r=analyze_report("2.5 tCO2e was recorded for Scope 3 emissions", {"3":3000}, use_nlp=True); print(json.dumps(r)); assert r["method"]=="qwen_grounded_hybrid" and r["extraction"]["status"]=="completed"; print(internal_urlopen("http://intelligence:8090/health",timeout=10).read().decode())'
check 'Python regressions' env -u PYTHONOPTIMIZE PYTHONPATH=backend "$PYTHON_BIN" -m pytest tests --ignore=tests/integration -q
if [[ ${1:-} == --acceptance ]]; then
  echo 'Controlled acceptance tests can create persistent demonstration records and ledger transactions.'
  read -r -p 'Type DEMO to continue: ' answer
  if [[ $answer != DEMO ]]; then exit 2; fi
  for name in verify_auth verify_audit verify_automatic_anchoring verify_transaction_lifecycle verify_esg verify_unified_intelligence verify_automation verify_regulatory; do
    check "$name" env -u PYTHONOPTIMIZE "$PYTHON_BIN" "tests/integration/$name.py"
  done
fi
exit "$fail"
