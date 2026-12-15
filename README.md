<div align="center">

# V E R I D I A N

### Climate Evidence Intelligence

**Evidence-driven verification. Standards-aware intelligence.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB)
![Docker](https://img.shields.io/badge/Docker-Infrastructure-2496ED)
![TensorFlow](https://img.shields.io/badge/TensorFlow-ML-FF6F00)
![Blockchain](https://img.shields.io/badge/Blockchain-Hyperledger_Fabric-164E3D)
![AI](https://img.shields.io/badge/Local_AI-Qwen_3.5_4B-111111)

![Tests](https://img.shields.io/badge/Tests-557_passed-167D55)
![Workflows](https://img.shields.io/badge/Workflows-8%2F8-167D55)
![Quality](https://img.shields.io/badge/Quality_Gates-9%2F9-167D55)

**Designed and developed by Haziq Shahzad**

</div>

---

## Overview

VERIDIAN is a local-first climate evidence verification
and ESG intelligence platform integrating blockchain,
automated emissions tracking, machine learning,
cryptographic assurance and standards-aware reporting.

> Can this climate claim be verified?

The platform separates deterministic verification from
AI-assisted advisory analysis, maintaining evidence
integrity, human authorization and persistent audit records.

## Core capabilities

| Engine | Functionality |
|---|---|
| Blockchain | Carbon credit lifecycle and registry conflict inspection |
| Emissions | Scope 1, Scope 2 and TensorFlow Scope 3 estimation |
| Assurance | SHA-256 and Ed25519 evidence verification |
| Greenwashing | NLP, claim comparison and ML analytics |
| DevSecOps | Software quality and security gate inspection |
| Regulatory | Standards mapping and disclosure readiness |

## 01 — System Architecture

```mermaid
flowchart TD
    A["Evidence and CSV Files"] --> B["React Workspace"]
    B --> C["FastAPI Orchestrator"]
    C --> D["Human Authorization"]
    D --> E["Workflow Router"]

    subgraph Engines["Six Verification Engines"]
        F["Hyperledger Fabric"]
        G["Emissions Intelligence"]
        H["Cryptographic Assurance"]
        I["Greenwashing Detection"]
        J["DevSecOps Inspection"]
        K["Regulatory Readiness"]
    end

    E --> F & G & H & I & J & K
    F & G & H & I & J & K --> L["Verified Findings"]
    M["Standards Context"] --> N["Technical Assessment"]
    L --> N
    N --> O["Local Qwen"]
    O --> P["Output Validation"]
    P --> Q["Intelligence Report"]
    L --> R[("PostgreSQL")]
    P --> R

    classDef core fill:#164E3D,color:#FFFFFF,stroke:#398562
    class C,D,E,N,O,P core
```

## 02 — Network Architecture

```mermaid
flowchart TD
    A["Local Browser"] --> B["Vite :5173"]
    B --> C["Verification API :18176"]
    C --> D["Ollama :11434"]

    subgraph Demo["Verification Network"]
        E[("Verification PostgreSQL")]
    end

    C --> E
    C --> F["Fabric Gateway / Unix Socket"]

    subgraph Fabric["Fabric Network"]
        G["Organization 1 Peer"]
        H["Organization 2 Peer"]
        I["Orderer"]
        J["Certificate Authorities"]
    end

    F --> G & H
    G & H --> I
    J -.-> G & H

    subgraph Telemetry["Internal Telemetry Network"]
        K["Meter Simulators"] --> L["MQTT :1883"]
        L --> M["Ingestion Worker"]
        M --> N[("InfluxDB")]
    end

    subgraph Database["Internal Database Network"]
        O[("Collection PostgreSQL")]
        P["Analytics Workers"]
    end

    M --> O --> P
    Q["Collection API :18175"] --> O

    classDef core fill:#164E3D,color:#FFFFFF,stroke:#398562
    class B,C,D,F,Q core
```

Collection and demonstration verification databases
are separate. The diagram represents logical connectivity.

## 03 — Data Flow Architecture

```mermaid
flowchart LR
    A["Evidence"] --> B["SHA-256 Digest"]
    B --> C["Schema Validation"]
    C --> D["Authorized Execution"]
    D --> E["Structured Findings"]
    E --> F["Control Assessment"]
    G["Standards Metadata"] --> F
    F --> H["Grounded AI Context"]
    H --> I["Local Qwen"]
    I --> J["Validated Advisory Output"]
    J --> K["Verification Report"]
    E --> L[("Persistent Records")]
    J --> L

    classDef core fill:#164E3D,color:#FFFFFF,stroke:#398562
    class D,F,I,J core
```

## 04 — Execution Workflow

```mermaid
sequenceDiagram
    actor User
    participant UI as React Workspace
    participant API as FastAPI
    participant Gate as Authorization
    participant Engine as Verification Engine
    participant AI as Local Qwen
    participant DB as PostgreSQL

    User->>UI: Upload evidence
    UI->>API: Request verification plan
    API->>Gate: Validate identity and evidence
    Gate-->>UI: Confirmation required
    User->>UI: Approve execution
    UI->>API: Submit confirmation
    API->>Gate: Validate and consume token

    alt Authorized
        Gate->>Engine: Execute workflow
        Engine-->>API: Structured findings
        API->>DB: Persist verification
        UI->>API: Request analysis
        API->>AI: Grounded advisory context
        AI-->>API: Approved guidance selection
        API->>API: Validate output
        API->>DB: Persist analysis
        API-->>UI: Intelligence report
    else Invalid or replayed
        Gate-->>API: Reject execution
        API-->>UI: Authorization error
    end
```

## 05 — Security Architecture

```mermaid
flowchart TD
    A["Authenticated User"] --> B["Session Authentication"]
    B --> C["Role and Ownership Checks"]
    C --> D["Origin Validation"]

    subgraph Execution["Execution Trust Boundary"]
        E["Evidence Schema Validation"]
        F["SHA-256 Evidence Binding"]
        G["Expiring Confirmation"]
        H["Single-use Authorization"]
        I["Approved Engine"]
    end

    D --> E --> F --> G --> H --> I

    subgraph Trust["Cryptographic Trust"]
        J["Ed25519 Verification"]
        K["Fabric MSP Identity"]
        L["Peer Consistency"]
    end

    I --> J & K & L

    subgraph Advisory["AI Advisory Boundary"]
        M["Approved Facts"]
        N["Local Qwen"]
        O["Output Validation"]
        P["Deterministic Fallback"]
    end

    I --> M --> N --> O
    O -->|Invalid output| P
    O --> Q["Audit Records"]
    P --> Q
    I --> Q
    Q --> R["Human Review"]

    classDef core fill:#164E3D,color:#FFFFFF,stroke:#398562
    class B,C,D,F,G,H,O core
```

## 06 — Deployment Architecture

```mermaid
flowchart TD
    subgraph Windows["Windows 11 Workstation"]
        A["Browser"]
        B["NVIDIA RTX 5070"]

        subgraph WSL["Ubuntu WSL"]
            C["React / Vite"]
            D["Ollama / Qwen 3.5 4B"]
            E["Go Fabric Gateway"]

            subgraph Docker["Docker Runtime"]
                F["Verification API"]
                G[("Verification Database")]
                H["Collection API"]
                I[("Collection Database")]
                J["MQTT and Simulators"]
                K["InfluxDB and Workers"]
                L["Fabric Peers and Orderer"]
                M["Fabric CAs and Chaincode"]
            end
        end
    end

    A --> C --> F
    F --> G
    F --> D --> B
    F --> E --> L
    L --> M
    H --> I
    J --> K --> I

    classDef core fill:#164E3D,color:#FFFFFF,stroke:#398562
    class C,D,E,F,H core
```

## Verification workflows

| Workflow | Purpose |
|---|---|
| Purchased electricity | Scope 2 reconciliation |
| Natural gas combustion | Scope 1 reconciliation |
| Freight transportation | Scope 3 estimation |
| Carbon credit inspection | Blockchain verification |
| Cryptographic assurance | Evidence integrity |
| Sustainability claim analysis | Greenwashing detection |
| Software quality inspection | Historical quality assessment |
| Regulatory readiness | Disclosure readiness |

## Example verification

| Metric | Result |
|---|---:|
| Electricity consumed | 10,000 kWh |
| User-supplied emissions factor | 0.40 kg CO2e/kWh |
| Calculated emissions | 4.00 tCO2e |
| Reported emissions | 3.00 tCO2e |
| Discrepancy | 1.00 tCO2e |
| Understatement | 25% |

VERIDIAN produces structured findings, technical control
assessments, candidate standards references, corrective
actions and validated advisory explanations.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| Blockchain | Hyperledger Fabric, Go |
| Databases | PostgreSQL, InfluxDB |
| Telemetry | MQTT, Mosquitto |
| Machine learning | TensorFlow, NLP |
| Local intelligence | Ollama, Qwen 3.5 4B |
| Cryptography | SHA-256, Ed25519 |
| Infrastructure | Docker, WSL |
| DevSecOps | GitHub Actions, Ruff, Bandit, pip-audit, CycloneDX, pytest |

## Engineering validation

Recorded on 15 December 2026.

| Validation | Result |
|---|---:|
| Backend unit tests | 515/515 |
| Targeted integration tests | 42/42 |
| Combined test results | 557/557 |
| Browser example workflows | 8/8 |
| DevSecOps quality gates | 9/9 |
| Pinned dependencies | 84/84 |
| System health checks | 5/5 |

Unit and integration results were recorded in separate
runs. The targeted suite does not represent every
integration test in the repository.

## Getting started

### Requirements

- Windows with Ubuntu WSL
- Docker and Docker Compose
- Python and Node.js
- Provisioned Hyperledger Fabric network
- Configured database and telemetry services
- Ollama with Qwen 3.5 4B

### Clone

```bash
git clone https://github.com/HaziqBinAfzal/VERIDIAN.git
cd VERIDIAN
```

### Local intelligence

```bash
ollama pull qwen3.5:4b
```

### Start the provisioned environment

```bash
bash scripts/start.sh
```

### System health

```bash
bash scripts/status.sh
```

### Workspace

http://localhost:5173

### Shutdown

```bash
bash scripts/stop.sh
```

The startup scripts target a provisioned environment.
A fully automated fresh-machine installation has not
been validated.

## Standards and regulatory context

- GHG Protocol Corporate Standard
- GHG Protocol Scope 2 Guidance
- GHG Protocol Scope 3 Standard
- TCFD
- SEC climate disclosure requirements
- EU CSRD
- European Sustainability Reporting Standards

## Implementation boundaries

- Demonstration telemetry and training data are simulated.
- Scope 3 estimates require real-world model validation.
- External registry conflict detection uses test data.
- Cryptographic integrity does not grant independent assurance.
- Standards references require authoritative source review.
- Retrieved candidate references may be excluded from interpretation.
- Regulatory readiness does not certify legal compliance.
- Final disclosures require qualified human review.
- Runtime credentials and generated examination evidence are excluded.

## Academic context

**Qualification:** EduQual Level 6 — Artificial Intelligence Operations

**Topic 175:** Orchestrating Carbon Credit and ESG Data
Verification Blockchain Platform with Automated Emissions
Tracking, Third-Party Audit Integration, and Regulatory-Grade
Sustainability Reporting for Corporate Climate Accountability.

---

<div align="center">

**VERIDIAN — Climate Evidence Intelligence**

Designed and developed by **Haziq Shahzad**

</div>
