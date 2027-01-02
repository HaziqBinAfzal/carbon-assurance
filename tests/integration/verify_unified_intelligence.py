import getpass
import json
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

    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            return response.status, json.loads(response.read())

    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


status, _ = request("/api/intelligence/analyses")
assert status == 401

print("[PASS] Anonymous access denied")

email = input("Administrator email: ")
password = getpass.getpass("Administrator password: ")

status, result = request(
    "/api/auth/login",
    {"email": email, "password": password},
)

assert status == 200, result

token = result["access_token"]


def benchmark_record(emissions):
    return {
        "sector": "Demonstration logistics",
        "period": "2027",
        "activity_unit": "tonne-km",
        "scope": 3,
        "emissions_kg": emissions,
        "activity": 100,
    }


try:
    status, result = request(
        "/api/intelligence/analyses",
        {
            "evidence_id": "1621de12-7296-45a3-acef-3e293ec76565",
            "report_text": (
                "Scope 1 emissions: 26.8 kg CO2e. "
                "Scope 2 emissions: 30 kg CO2e."
            ),
            "scope3": {
                "distance_km": 500,
                "cargo_tonnes": 10,
                "kg_co2e_per_tonne_km": 0.1,
                "reported_kg_co2e": 350,
            },
            "benchmark": {
                "company": benchmark_record(150),
                "peers": [
                    benchmark_record(80),
                    benchmark_record(100),
                    benchmark_record(120),
                ],
            },
        },
        token,
    )

    assert status == 201, (status, result)

    analysis_id = result["id"]
    results = result["results"]

    assert results["evidence_integrity_verified"]
    assert results["blockchain_transaction_id"]

    print("[PASS] Blockchain-backed evidence verification")

    references = results["reference_emissions_kg"]

    assert references["1"] == 26.8
    assert references["2"] == 40

    print("[PASS] Recorded emissions references")

    assert results["claim_anomalies"]

    print("[PASS] NLP claim extraction")

    estimate = results["scope3_estimation"]

    assert estimate["deterministic_reference_kg_co2e"] == 500
    assert estimate["validation"]["anomaly_detected"]

    print("[PASS] TensorFlow Scope 3 estimation")

    anomaly = results["scope3_anomaly"]

    assert anomaly["method"] == "tensorflow_autoencoder"
    assert anomaly["anomaly_detected"]

    print("[PASS] ML anomaly detection")

    assert results["peer_benchmark"] is not None

    print("[PASS] Industry benchmarking")

    assert not results["assurance_granted"]
    assert not results["regulatory_validated"]

    status, saved = request(
        "/api/intelligence/analyses/" + analysis_id,
        token=token,
    )

    assert status == 200, saved
    assert saved["analysis_integrity_verified"]
    assert saved["results"] == results

    print("[PASS] Persistent analysis retrieval")
    print("[PASS] SHA-256 integrity verification")

    print("\n===== ANALYSIS RESULTS =====")
    print(json.dumps(saved, indent=2))

finally:
    request("/api/auth/logout", {}, token)

print("[PASS] Unified AI acceptance completed")
