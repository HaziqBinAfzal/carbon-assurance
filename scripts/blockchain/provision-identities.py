"""Provision isolated demonstration signing identities."""

import getpass
import json
import os
import subprocess
from pathlib import Path

import psycopg
from argon2 import PasswordHasher

SIGNERS = {
    "operator-a": ("Org1MSP", "operator"),
    "operator-b": ("Org1MSP", "operator"),
    "verifier": ("Org2MSP", "verifier"),
    "registry": ("Org2MSP", "registry"),
}

passwords = {}

for alias in SIGNERS:
    password = getpass.getpass(f"Password for {alias}: ")

    if not 12 <= len(password) <= 256:
        raise SystemExit("Passwords must contain 12–256 characters")

    if password in passwords.values():
        raise SystemExit("Use separate passwords for each identity")

    passwords[alias] = password

hasher = PasswordHasher()

identities = []

for alias, (msp, role) in SIGNERS.items():
    identities.append({
        "alias": alias,
        "msp": msp,
        "role": role,
        "email": f"{alias}@carbon-assurance.invalid",
        "password_hash": hasher.hash(passwords[alias]),
    })

print(json.dumps(identities))
