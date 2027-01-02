"""Provision demonstration operators using existing Fabric identities."""

import getpass
import json
import subprocess
import uuid

COMPOSE = ["bash", "scripts/compose-full.sh"]


def run(args, data=None):
    return subprocess.run(
        args,
        input=data if data is not None else "",
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()



def fabric_identity(alias):
    fingerprint = run(
        COMPOSE + [
            "exec", "-T", "blockchain-signer",
            "python", "-c",
            "import hashlib, ssl, sys; "
            "from pathlib import Path; "
            "p = Path('/opt/fabric-signers') / sys.argv[1] / 'msp/signcerts'; "
            "files = list(p.iterdir()); "
            "assert len(files) == 1; "
            "print(hashlib.sha256(ssl.PEM_cert_to_DER_cert("
            "files[0].read_text())).hexdigest())",
            alias,
        ]
    )

    if len(fingerprint) != 64:
        raise RuntimeError("Invalid certificate fingerprint")

    return "certificate-sha256:" + fingerprint


def quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def password_hash(password):
    return run(
        COMPOSE + [
            "exec", "-T", "backend",
            "python", "-c",
            "import sys; from argon2 import PasswordHasher; "
            "print(PasswordHasher().hash(sys.stdin.read()))",
        ],
        password,
    )


records = []
passwords = set()

for alias in ("verifier", "registry"):
    identity = fabric_identity(alias)

    password = getpass.getpass(
        f"Create password for {alias}: "
    )

    if not 4 <= len(password) <= 256:
        raise SystemExit("Password must contain 4–256 characters")

    if password in passwords:
        raise SystemExit("Use different passwords")

    passwords.add(password)

    records.append({
        "alias": alias,
        "identity": identity,
        "hash": password_hash(password),
        "organization_id": str(uuid.uuid4()),
        "user_id": str(uuid.uuid4()),
    })

if records[0]["identity"] == records[1]["identity"]:
    raise RuntimeError("Fabric identities must be distinct")

sql = ["BEGIN;"]

for record in records:
    alias = record["alias"]
    org = quote(record["organization_id"])
    user = quote(record["user_id"])
    email = quote(f"{alias}@carbon-assurance.invalid")
    identity = quote(record["identity"])
    hashed = quote(record["hash"])

    sql.append(f"""
INSERT INTO assurance.organizations (id, name)
VALUES ({org}, {quote("Demonstration " + alias)});

INSERT INTO assurance.users (
    id, organization_id, email, password_hash,
    full_name, role, is_active
)
VALUES (
    {user}, {org}, {email}, {hashed},
    {quote(alias)}, 'operator', true
);

INSERT INTO assurance.blockchain_identities (
    user_id, signer_alias, fabric_identity,
    msp_id, signing_role, enabled
)
VALUES (
    {user}, {quote(alias)}, {identity},
    'Org2MSP', {quote(alias)}, true
);
""")

sql.append("COMMIT;")

run(
    COMPOSE + [
        "exec", "-T", "postgres",
        "psql", "-X", "-U", "carbon",
        "-d", "carbon_assurance",
        "-v", "ON_ERROR_STOP=1",
    ],
    "\n".join(sql),
)

print("[PASS] Verifier and registry identities provisioned")
