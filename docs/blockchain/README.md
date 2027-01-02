# Carbon Assurance Blockchain

## Purpose

Implement a permissioned distributed ledger for
carbon credit verification and lifecycle management.

## Examination Objectives

- LO1.1: Immutable issuance, transfer and retirement.
- LO1.2: Smart contract verification.
- LO1.3: Cross-registry double-counting prevention.

## Selected Technology

- Hyperledger Fabric 2.5.17
- Fabric CA 1.5.17
- Go chaincode
- LevelDB world state
- TLS-secured communication
- Raft ordering service

## Network Design

- Corporate organization
- Verification organization
- One ordering organization
- Two endorsing peers
- One ordering node
- Three certificate authorities

## Security Requirements

- Organization-specific identities.
- Explicit transaction authorization.
- Multi-organization endorsement.
- Protected private keys.
- No private credentials committed to GitHub.
- Deterministic smart contract execution.

## Development Approach

Official Fabric reference infrastructure is used
as a local development starting point.

Carbon Assurance business logic, smart contracts,
gateway integration and tests are developed separately.

## Limitations

The initial network is a local examination deployment.
It does not provide production high availability.

External carbon registry integrations must be
distinguished from controlled demonstration registries.

## Status

Infrastructure installation in progress.
No blockchain examination objectives verified yet.
