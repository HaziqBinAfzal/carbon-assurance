# System Architecture Diagram

Status: Proposed

```mermaid
flowchart TD
    User[Corporate User]
    Auditor[Third-Party Auditor]
    UI[React Frontend]
    API[FastAPI Backend]
    Auth[Authentication and Authorization]
    Sensor[IoT Measurements]
    MQTT[MQTT Broker]
    Ingestion[Measurement Ingestion]
    TSDB[(InfluxDB)]
    DB[(PostgreSQL)]
    Files[(Protected Evidence Storage)]
    Emissions[Emissions Engine]
    AI[TensorFlow and NLP]
    Audit[Audit Verification]
    Gateway[Fabric Gateway]
    Fabric[Hyperledger Fabric]
    Reports[Regulatory Reporting]
    Sources[Regulatory Sources]
    CI[GitHub Actions]

    User --> UI
    Auditor --> UI
    UI --> API
    API --> Auth

    Sensor --> MQTT
    MQTT --> Ingestion
    Ingestion --> TSDB
    TSDB --> Emissions

    Auth --> Emissions
    Auth --> AI
    Auth --> Audit
    Auth --> Gateway
    Auth --> Reports

    Emissions --> DB
    DB --> AI
    AI --> DB
    Audit --> Files
    Audit --> DB
    Gateway --> Fabric
    Sources --> Reports
    DB --> Reports
    CI -.-> API
    CI -.-> Fabric
```
