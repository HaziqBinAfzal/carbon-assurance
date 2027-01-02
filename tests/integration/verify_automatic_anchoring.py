import base64
import getpass
import hashlib
import json
import time
import urllib.request
import urllib.error
import uuid

BASE = "http://127.0.0.1:18081"


def request(method, path, token=None, payload=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(
        BASE + path,
        method=method,
        headers=headers,
        data=(
            json.dumps(payload).encode()
            if payload is not None
            else None
        ),
    )

    try:
        with urllib.request.urlopen(req, timeout=40) as res:
            raw = res.read()
            return res.status, json.loads(raw) if raw else None

    except urllib.error.HTTPError as exc:
        raw = exc.read()
        return exc.code, json.loads(raw) if raw else None


email = input("Administrator email: ").strip()
password = getpass.getpass("Administrator password: ")

status, login = request(
    "POST",
    "/api/auth/login",
    payload={"email": email, "password": password},
)

assert status == 200, login

token = login["access_token"]

try:
    content = json.dumps({
        "type": "controlled_integration_test",
        "test_id": str(uuid.uuid4()),
        "purpose": "Automatic blockchain evidence anchoring",
        "demonstration_only": True,
    }, sort_keys=True).encode()

    expected = hashlib.sha256(content).hexdigest()

    status, evidence = request(
        "POST",
        "/api/audit/evidence",
        token,
        {
            "title": "Automatic anchoring integration test",
            "media_type": "application/json",
            "content_base64": base64.b64encode(content).decode(),
        },
    )

    assert status == 201, evidence

    evidence_id = evidence["id"]

    assert evidence["sha256"] == expected

    print("[PASS] Evidence created through authenticated API")
    print("Evidence ID:", evidence_id)

    path = f"/api/audit/evidence/{evidence_id}/verify-blockchain"

    deadline = time.monotonic() + 180

    while time.monotonic() < deadline:
        status, proof = request("POST", path, token)

        if status == 200:
            assert proof["integrity_verified"] is True
            assert proof["blockchain_sha256"] == expected
            assert proof["anchor_transaction_id"]
            assert proof["assurance_granted"] is False

            print(json.dumps(proof, indent=2))

            print("[PASS] Automatic Fabric anchoring")
            print("[PASS] Independent SHA-256 comparison")
            print("[PASS] Actual ledger transaction verified")

            break

        if status not in (502, 503):
            raise RuntimeError(f"Unexpected response: {status}: {proof}")

        print("Waiting for anchoring worker...")
        time.sleep(5)

    else:
        raise RuntimeError("Automatic anchoring timed out")

finally:
    request("POST", "/api/auth/logout", token)

print("[PASS] Automatic anchoring integration completed")
