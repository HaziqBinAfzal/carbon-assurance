# Carbon Assurance API Contract

Exported from the running backend.

Total API paths: 44

| Method | Endpoint |
|---|---|
| GET | `/api/administration/identity-summary` |
| GET | `/api/architecture` |
| GET | `/api/architecture/runtime` |
| POST | `/api/audit/collect/emissions` |
| GET | `/api/audit/evidence` |
| POST | `/api/audit/evidence` |
| GET | `/api/audit/evidence/{evidence_id}/content` |
| POST | `/api/audit/evidence/{evidence_id}/grant` |
| GET | `/api/audit/evidence/{evidence_id}/history` |
| POST | `/api/audit/evidence/{evidence_id}/revoke` |
| POST | `/api/audit/evidence/{evidence_id}/verify` |
| POST | `/api/audit/evidence/{evidence_id}/verify-blockchain` |
| POST | `/api/auth/login` |
| POST | `/api/auth/logout` |
| GET | `/api/auth/me` |
| GET | `/api/automation/jobs` |
| GET | `/api/automation/runs` |
| GET | `/api/blockchain/credits/{credit_id}` |
| GET | `/api/blockchain/credits/{credit_id}/history` |
| POST | `/api/blockchain/duplicates/check` |
| GET | `/api/blockchain/evidence/{evidence_id}/anchor` |
| POST | `/api/blockchain/registry/conflicts` |
| GET | `/api/blockchain/transactions` |
| POST | `/api/blockchain/transactions` |
| GET | `/api/blockchain/transactions/identity` |
| GET | `/api/blockchain/transactions/{request_id}` |
| GET | `/api/emissions/measurements` |
| GET | `/api/emissions/summary` |
| POST | `/api/esg/benchmark` |
| POST | `/api/esg/claims/analyze` |
| GET | `/api/intelligence/analyses` |
| POST | `/api/intelligence/analyses` |
| GET | `/api/intelligence/analyses/{analysis_id}` |
| POST | `/api/intelligence/anomaly/detect` |
| GET | `/api/intelligence/health` |
| GET | `/api/intelligence/model` |
| POST | `/api/intelligence/scope3/estimate` |
| GET | `/api/regulatory/reports` |
| POST | `/api/regulatory/reports` |
| GET | `/api/regulatory/reports/{report_id}` |
| GET | `/api/regulatory/reports/{report_id}/history` |
| POST | `/api/regulatory/reports/{report_id}/submit` |
| GET | `/api/regulatory/sources` |
| POST | `/api/regulatory/sources/{source_id}/check` |
| GET | `/api/regulatory/sources/{source_id}/history` |
| GET | `/api/regulatory/submissions` |
| GET | `/health` |
| GET | `/ready` |
