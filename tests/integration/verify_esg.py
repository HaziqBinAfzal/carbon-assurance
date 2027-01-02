import json
import getpass
import urllib.request
import urllib.error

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

    with urllib.request.urlopen(req, timeout=30) as response:
        raw = response.read()
        return json.loads(raw) if raw else None

email = input("Administrator email: ").strip()
password = getpass.getpass("Administrator password: ")

token = request(
    "/api/auth/login",
    {"email": email, "password": password},
)["access_token"]

try:
    evidence_id = "1621de12-7296-45a3-acef-3e293ec76565"

    payload = {
        "evidence_id": evidence_id,
        "report_text": (
            "Scope 1 emissions were 26.8 kg CO2e. "
            "Scope 2 emissions were 30 kg CO2e. "
            "Scope 3 emissions were 500 kg CO2e."
        ),
    }

    result = request(
        "/api/esg/claims/analyze",
        payload,
        token,
    )

    print(json.dumps(result, indent=2))

    assert result["evidence_integrity_verified"]
    assert result["claims_extracted"] == 3

    claims = {
        item["scope"]: item
        for item in result["claims"]
    }

    assert claims[1]["status"] == "within_demonstration_threshold"
    assert claims[2]["status"] == "review_required"
    assert claims[2]["difference_percent"] == 25
    assert claims[3]["status"] == "insufficient_evidence"

    assert not result["assurance_granted"]

    print("[PASS] Evidence-backed NLP claim extraction")
    print("[PASS] 25% Scope 2 underreporting detected")
    print("[PASS] Unsupported Scope 3 claim not accepted")

    company = {
        "sector": "Manufacturing",
        "period": "2027",
        "scope": 2,
        "activity_unit": "product",
        "emissions_kg": 150,
        "activity": 100,
    }

    peers = [
        {**company, "emissions_kg": amount}
        for amount in (80, 100, 120)
    ]

    result = request(
        "/api/esg/benchmark",
        {"company": company, "peers": peers},
        token,
    )

    print(json.dumps(result, indent=2))

    assert result["peer_count"] == 3
    assert result["peer_median_intensity"] == 1
    assert result["difference_from_median_percent"] == 50

    print("[PASS] Automated peer benchmarking")

finally:
    request("/api/auth/logout", {}, token)

print("[PASS] Authenticated ESG acceptance completed")
