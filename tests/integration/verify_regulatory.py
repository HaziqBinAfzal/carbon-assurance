import json
import getpass
import urllib.request
import time

from decimal import Decimal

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

    with urllib.request.urlopen(req, timeout=60) as response:
        raw = response.read()
        return json.loads(raw) if raw else None


for attempt in range(30):
    try:
        request("/ready")
        break
    except OSError:
        time.sleep(2)
else:
    raise RuntimeError("Backend not ready")


email = input("Administrator email: ").strip()
password = getpass.getpass("Administrator password: ")

token = request(
    "/api/auth/login",
    {"email": email, "password": password},
)["access_token"]

try:
    evidence_id = "1621de12-7296-45a3-acef-3e293ec76565"

    for framework in ("GHG_PROTOCOL", "TCFD"):
        result = request(
            "/api/regulatory/reports",
            {
                "framework": framework,
                "evidence_id": evidence_id,
            },
            token,
        )

        report_id = result["id"]
        report = result["report"]

        assert Decimal(
            report["recorded_total_kg_co2e"]
        ) == Decimal("66.8")

        assert report["compliance_status"] == "not_determined"
        assert not report["assurance_granted"]

        print(json.dumps(result, indent=2))

        print("[PASS] Generated report:", framework)

        saved = request(
            f"/api/regulatory/reports/{report_id}",
            token=token,
        )

        assert saved["integrity_verified"]

        print("[PASS] Persistent report integrity")

        submission = request(
            f"/api/regulatory/reports/{report_id}/submit",
            {"destination": "Examination internal review"},
            token,
        )

        assert not submission["external_submission"]

        assert submission["status"] == (
            "internal_review_requested"
        )

        history = request(
            f"/api/regulatory/reports/{report_id}/history",
            token=token,
        )

        events = {
            event["event_type"]
            for event in history
        }

        assert {
            "report_generated",
            "internal_review_requested",
        }.issubset(events)

        print("[PASS] Submission audit trail")

    sources = request(
        "/api/regulatory/sources",
        token=token,
    )

    assert len(sources) == 4

    print("[PASS] Regulatory source registry")

    successful = 0

    for source in sources:
        source_id = source["id"]

        result = request(
            f"/api/regulatory/sources/{source_id}/check",
            {},
            token,
        )

        print(json.dumps(result, indent=2))

        history = request(
            f"/api/regulatory/sources/{source_id}/history",
            token=token,
        )

        assert len(history) >= 1

        if result["retrieval_successful"]:
            successful += 1
            print("[PASS] Official source retrieved:", source_id)
        else:
            print("[WARN] Source retrieval failed:", source_id)

    print("Official sources retrieved:", successful, "/", len(sources))

    print("[PASS] Regulatory check history persisted")

    if successful == 0:
        print("[WARN] External connectivity requires investigation")

finally:
    request("/api/auth/logout", {}, token)

print("[PASS] Regulatory acceptance workflow completed")
