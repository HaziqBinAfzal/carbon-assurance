# ADR 0001 - System Architecture

Status: Proposed

## Context

Carbon Assurance must demonstrate 18 examination
requirements while remaining understandable,
maintainable and reproducible.

## Decision

Use a modular application backend supported by
specialized infrastructure components.

## Components

- React and TypeScript frontend.
- FastAPI application backend.
- PostgreSQL business data storage.
- InfluxDB time-series storage.
- MQTT broker for emissions ingestion.
- Hyperledger Fabric permissioned blockchain.
- Go smart contracts.
- TensorFlow machine learning.
- NLP-based sustainability claim analysis.
- Docker Compose deployment.
- GitHub Actions CI/CD.

## Design Principles

- Clear separation of responsibilities.
- Traceable data and calculations.
- Least-privilege access.
- Persistent records.
- Explicit failure handling.
- Reproducible deployment.
- Readable and testable implementation.

## Alternatives

Microservices and Kubernetes are not selected
for the initial examination deployment because
they introduce additional operational complexity.

A conventional database alone is insufficient
to demonstrate the required blockchain lifecycle.

## Limitations

External registry and regulatory integrations
depend on available access and interfaces.

Machine learning predictions require documented
training data, evaluation and uncertainty handling.

Technology versions require compatibility testing.

## Verification

The architecture must be validated through
integration tests, security tests, deployment
verification and examination demonstrations.
