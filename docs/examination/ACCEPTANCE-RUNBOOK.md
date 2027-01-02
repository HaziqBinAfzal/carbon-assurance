# Consolidated backend acceptance

Run `bash scripts/recover-fabric.sh` only when recovery is needed. It starts existing containers and checks peer channel access, without recreating the ledger. Run `bash scripts/verify-backend.sh` for read-only probes and local regression tests. The optional `--acceptance` mode prompts for explicit confirmation and invokes existing integration scripts; it creates persistent demo data and requires provisioned credentials and fixtures. Some legacy scripts assume fixed evidence IDs and exact telemetry totals; failures may indicate missing fixtures rather than code defects. Do not alter real records to satisfy tests. A peer CLI may require its existing MSP environment to query a channel.

| Objective | Evidence to collect | Remaining limitations |
|---|---|---|
| 1.1 | transaction lifecycle and history | controlled ledger |
| 1.2 | chaincode validation tests | configured demo standards |
| 1.3 | duplicate and registry conflict tests | controlled registries |
| 2.1 | MQTT worker and emissions collection | sensor simulation not independent measurement |
| 2.2 | Scope 3 model metadata and unified analysis | synthetic transport training |
| 2.3 | anomaly inference and unified analysis | synthetic training range |
| 3.1 | auth, authorization and blockchain audit scripts | provisioned auditor required |
| 3.2 | automatic anchoring and automation | live worker acceptance |
| 3.3 | evidence integrity and independent digest verification | actual ledger query required |
| 4.1 | unified analysis and anomaly tests | screening not proof of greenwashing |
| 4.2 | ESG benchmarking tests | supplied peers not independently verified |
| 4.3 | Qwen live probe and ESG integration | bounded quantitative extraction |
| 5.1 | regression, chaincode tests, security scans | full security review required |
| 5.2 | calculation and regulatory regression tests | controlled fixtures |
| 5.3 | GitHub Actions run | local tests do not prove CI passed |
| 6.1 | regulatory automation and source history | content change detection, not legal assessment |
| 6.2 | regulatory reporting integration | draft disclosures |
| 6.3 | regulatory submission history | demonstration submissions only |

Worker recovery retries database connection failures with capped backoff. The signing worker re-enters its existing interrupted-request recovery path; uncertain transactions are not automatically replayed. Existing advisory locks remain in place. No objective is automatically marked complete by these scripts.
