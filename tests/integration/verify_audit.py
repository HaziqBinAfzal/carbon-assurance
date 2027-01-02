import json
import base64
import hashlib
import getpass
import urllib.request
import urllib.error
import time

BASE = "http://127.0.0.1:18081"


def request(path, payload=None, token=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = "Bearer " + token

    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode()
        if payload is not None else None,
        headers=headers,
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read()
            return json.loads(raw) if raw else None

    except urllib.error.HTTPError as exc:
        print("HTTP error:", exc.code)
        print(exc.read().decode())
        raise


for attempt in range(30):
    try:
        request("/ready")
        break
    except OSError:
        time.sleep(2)
else:
    raise RuntimeError("Backend not ready")

print("[PASS] Backend ready")

schema = request("/openapi.json")

assert "/api/audit/evidence" in schema["paths"]

print("[PASS] Audit API registered")

try:
    request("/api/audit/evidence")
except urllib.error.HTTPError as exc:
    assert exc.code == 401
else:
    raise AssertionError("Anonymous access permitted")

print("[PASS] Anonymous access rejected")

email = input("Administrator email: ").strip()
password = getpass.getpass("Administrator password: ")

login = request(
    "/api/auth/login",
    {"email": email, "password": password},
)

token = login["access_token"]

try:
    evidence = request(
        "/api/audit/collect/emissions",
        {"hours": 24},
        token,
    )

    evidence_id = evidence["id"]

    print("[PASS] Automated evidence collection")
    print("Evidence ID:", evidence_id)
    print("SHA-256:", evidence["sha256"])

    result = request(
        f"/api/audit/evidence/{evidence_id}/verify",
        {},
        token,
    )

    assert result["integrity_verified"]
    assert not result["assurance_granted"]

    print("[PASS] Cryptographic integrity verified")

    document = request(
        f"/api/audit/evidence/{evidence_id}/content",
        token=token,
    )

    raw = base64.b64decode(document["content_base64"])

    assert hashlib.sha256(raw).hexdigest() == evidence["sha256"]

    collected = json.loads(raw)

    assert collected["measurement_count"] > 0

    print("[PASS] Independent evidence hash verification")
    print("Collected measurements:", collected["measurement_count"])

    history = request(
        f"/api/audit/evidence/{evidence_id}/history",
        token=token,
    )

    events = {event["event_type"] for event in history}

    assert {
        "evidence_collected",
        "integrity_verified",
        "evidence_accessed",
    }.issubset(events)

    print("[PASS] Persistent evidence audit trail")

    measurements = request(
        "/api/emissions/summary",
        token=token,
    )

    assert measurements["measurement_count"] > 0

    print("[PASS] Authenticated emissions API")

    intelligence = request(
        "/api/intelligence/scope3/estimate",
        {
            "distance_km": 500,
            "cargo_tonnes": 10,
            "kg_co2e_per_tonne_km": 0.1,
            "reported_kg_co2e": 350,
        },
        token,
    )

    assert intelligence["validation"]["anomaly_detected"]
    assert intelligence["validation"]["discrepancy_percent"] == 30

    print("[PASS] Authenticated TensorFlow API")

    print("\n===== ACCEPTANCE RESULTS =====")
    print(json.dumps({
        "evidence_id": evidence_id,
        "evidence_sha256": evidence["sha256"],
        "collected_measurements": collected["measurement_count"],
        "integrity_verified": True,
        "audit_events": sorted(events),
        "emissions_api": "passed",
        "intelligence_api": "passed",
    }, indent=2))

finally:
    request("/api/auth/logout", {}, token)

print("[PASS] Authenticated acceptance completed")
