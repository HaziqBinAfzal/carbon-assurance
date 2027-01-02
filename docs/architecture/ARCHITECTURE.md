# Carbon Assurance - System Architecture

Status: Proposed

## Deployment Model

Local containerized deployment using Docker Compose.

The initial deployment is intended for development
and examination demonstration, not production
regulatory certification.

## Application Architecture

The backend uses a modular architecture with
separate domains for:

- Authentication and authorization.
- Carbon credit verification.
- Emissions tracking.
- Third-party audit integration.
- ESG intelligence.
- Regulatory monitoring and reporting.

## Network Boundaries

Presentation network:
- Frontend and reverse proxy.

Application network:
- FastAPI backend.
- Authorized service integrations.

Data network:
- PostgreSQL.
- InfluxDB.
- MQTT broker.

Blockchain network:
- Fabric Gateway.
- Two peer organizations.
- Ordering service.
- Certificate authorities.

Only authorized components may communicate
across network boundaries.

## Host Ports

- Frontend: 127.0.0.1:18080
- Backend: 127.0.0.1:18081

Infrastructure services remain internal.

## Data Ownership

PostgreSQL:
Business records, identities, calculations,
audit decisions, claims and report metadata.

InfluxDB:
Timestamped emissions measurements.

Hyperledger Fabric:
Carbon credit transactions and integrity references.

Protected file storage:
Evidence documents and model artifacts.

## Primary Data Flows

1. Sensors publish measurements through MQTT.
2. The ingestion component validates measurements.
3. InfluxDB stores time-series records.
4. The emissions module calculates emissions.
5. AI modules estimate and identify inconsistencies.
6. Audit modules collect and verify evidence.
7. Authorized auditors record review decisions.
8. Eligible carbon credit transactions are
   validated through Fabric smart contracts.
9. Reporting modules generate traceable disclosures.

## Security Controls

- Role-based access control.
- Least-privilege service identities.
- Input validation.
- Protected credential storage.
- Password hashing.
- Evidence hashing and digital signatures.
- Network isolation.
- Automated dependency and secret scanning.
- Persistent audit trails.

## Failure Handling

- Reject invalid measurements.
- Prevent duplicate ingestion.
- Preserve pending verification records.
- Report unavailable infrastructure honestly.
- Reject unauthorized transactions.
- Never silently approve failed verification.
- Document backup and restoration procedures.

## Limitations

External registry integrations require authorized
access to real registry interfaces.

Regulatory screening does not guarantee compliance.

Controlled demonstration data must be labeled.

Blockchain integrity does not independently
establish the truth of source measurements.

## Verification

Architecture claims remain proposed until
deployment and integration tests pass.
