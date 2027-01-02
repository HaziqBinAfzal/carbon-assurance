import base64
import getpass
import hashlib
import json
import secrets
import subprocess
import urllib.request
import urllib.error
import uuid

BASE = "http://127.0.0.1:18081"
EVIDENCE = "1621de12-7296-45a3-acef-3e293ec76565"

def request(method, path, token=None, payload=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = None if payload is None else json.dumps(payload).encode()

    req = urllib.request.Request(
        BASE + path,
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(req, timeout=40) as response:
            body = response.read()
            return response.status, json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        body = exc.read()
        return exc.code, json.loads(body) if body else None

def expect(status, method, path, token=None, payload=None):
    actual, body = request(method, path, token, payload)

    assert actual == status, (
        f"{method} {path}: expected {status}, got {actual}: {body}"
    )

    print(f"[PASS] {method} {path} -> {actual}")

    return body

def db_script(source, *args):
    subprocess.run(
        [
            "bash", "scripts/compose-full.sh",
            "exec", "-T", "backend",
            "python", "-", *args,
        ],
        input=source,
        text=True,
        check=True,
    )

email = input("Administrator email: ").strip()
password = getpass.getpass("Administrator password: ")

admin = expect(
    200, "POST", "/api/auth/login",
    payload={"email": email, "password": password},
)["access_token"]

auditor_id = str(uuid.uuid4())
auditor_email = f"audit-test-{auditor_id}@example.invalid"
auditor_password = secrets.token_urlsafe(32)

path = f"/api/audit/evidence/{EVIDENCE}"
verify = path + "/verify-blockchain"

auditor = None
created = False

try:
    expect(401, "POST", verify)

    result = expect(200, "POST", verify, admin)

    assert result["integrity_verified"] is True
    assert result["assurance_granted"] is False

    db_script(
        """
import os
import sys
import psycopg
from argon2 import PasswordHasher

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    conn.execute(
        '''
        INSERT INTO assurance.users
        (id, email, password_hash, full_name, role)
        VALUES (%s,%s,%s,%s,'auditor')
        ''',
        (
            sys.argv[1],
            sys.argv[2],
            PasswordHasher().hash(sys.argv[3]),
            "Temporary Integration Auditor",
        ),
    )
""",
        auditor_id, auditor_email, auditor_password,
    )

    created = True

    auditor = expect(
        200, "POST", "/api/auth/login",
        payload={
            "email": auditor_email,
            "password": auditor_password,
        },
    )["access_token"]

    expect(404, "POST", verify, auditor)
    expect(404, "GET", path + "/content", auditor)

    expect(
        200, "POST", path + "/grant", admin,
        {"auditor_id": auditor_id},
    )

    content = expect(200, "GET", path + "/content", auditor)

    raw = base64.b64decode(content["content_base64"])

    proof = expect(200, "POST", verify, auditor)

    assert hashlib.sha256(raw).hexdigest() == proof["blockchain_sha256"]
    assert proof["integrity_verified"] is True

    print("[PASS] Auditor independently verified evidence digest")

    expect(
        200, "POST", path + "/revoke", admin,
        {"auditor_id": auditor_id},
    )

    expect(404, "POST", verify, auditor)
    expect(404, "GET", path + "/content", auditor)

    history = expect(200, "GET", path + "/history", admin)

    events = {item["event_type"] for item in history}

    assert {
        "access_granted",
        "access_revoked",
        "blockchain_integrity_verified",
    }.issubset(events)

    print("[PASS] Persistent audit history verified")

finally:
    try:
        if auditor:
            request("POST", "/api/auth/logout", auditor)
    finally:
        try:
            if created:
                db_script(
                    """
import os
import sys
import psycopg

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    conn.execute(
        "UPDATE assurance.users SET is_active=false WHERE id=%s",
        (sys.argv[1],),
    )
    conn.execute(
        "UPDATE assurance.sessions SET revoked_at=now() WHERE user_id=%s",
        (sys.argv[1],),
    )
""",
                    auditor_id,
                )
                print("[PASS] Temporary auditor disabled")
        finally:
            request("POST", "/api/auth/logout", admin)

print("[PASS] Blockchain-backed audit acceptance completed")
