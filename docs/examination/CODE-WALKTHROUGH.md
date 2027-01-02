# Carbon Assurance — Code Walkthrough

## 1. Backend Foundation

### Application Entry Point

File: backend/app/main.py

Responsibilities:
- Initialize FastAPI.
- Register API routers.
- Handle database errors.

### Configuration

File: backend/app/core/config.py

Responsibilities:
- Load environment configuration.
- Separate credentials from source code.

### Database Connectivity

File: backend/app/core/database.py

Responsibilities:
- Establish PostgreSQL connections.
- Verify database readiness.

### Cryptographic Security

File: backend/app/core/security.py

Responsibilities:
- Hash passwords using Argon2id.
- Verify stored password hashes.
- Generate random session tokens.
- Hash session tokens using SHA-256.

### Authentication

File: backend/app/services/authentication.py

Responsibilities:
- Validate credentials.
- Create persistent sessions.
- Resolve active sessions.
- Revoke sessions.
- Record security events.

### Authorization

File: backend/app/core/authorization.py

Responsibilities:
- Reject unauthenticated requests.
- Enforce permitted application roles.
- Record denied role-based access.

### Database Security

File: infrastructure/database/roles.sql

Responsibilities:
- Separate administrator and application roles.
- Restrict administrative privileges.
- Establish schema permissions.

### Database Migrations

File: infrastructure/database/migrations/0001_identity.sql

Responsibilities:
- Define organizations and users.
- Store session hashes.
- Store security events.
- Establish table-level permissions.

### Deployment

File: scripts/deploy.sh

Responsibilities:
- Initialize local configuration.
- Start PostgreSQL.
- Provision database permissions.
- Apply migrations.
- Build and start the backend.

## 2. Design Limitations

- Local demonstration deployment.
- No external production identity provider.
- Organization-specific business authorization remains pending.
- Security events are append-only for the application role,
  not immutable against database administrators.
- Login rate limiting remains pending.
- Production deployment requires TLS and additional hardening.

## 3. Remaining Examination Modules

- Blockchain and carbon credit lifecycle.
- Automated emissions tracking.
- Third-party auditing.
- ESG intelligence.
- Regulatory monitoring and reporting.
- DevSecOps.
- Frontend integration.

Each module will receive its own code walkthrough
after implementation and verification.
