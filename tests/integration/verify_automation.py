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
        with urllib.request.urlopen(req, timeout=60) as response:
            return response.status, json.loads(response.read())

    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


email = input("Administrator email: ")
password = getpass.getpass("Administrator password: ")

status, login = request(
    "/api/auth/login",
    {"email": email, "password": password},
)

assert status == 200, login
token = login["access_token"]

try:
    status, jobs = request(
        "/api/automation/jobs", token=token
    )

    assert status == 200
    assert len(jobs) >= 2

    print("[PASS] Authenticated automation schedules")

    status, runs = request(
        "/api/automation/runs", token=token
    )

    assert status == 200

    completed = [
        run for run in runs
        if run["status"] == "completed"
    ]

    monitoring = next(
        run for run in completed
        if run["job_id"] == "regulatory-monitoring"
    )

    assert monitoring["result"]["sources_checked"] >= 4

    print("[PASS] Persistent regulatory execution history")

    collection = next(
        run for run in completed
        if run["job_id"] == "emissions-collection"
        and run["result"].get("evidence_id")
    )

    evidence_id = collection["result"]["evidence_id"]

    print("[PASS] Persistent evidence collection history")

    status, verified = request(
        f"/api/audit/evidence/{evidence_id}/verify-blockchain",
        {},
        token,
    )

    assert status == 200, verified
    assert verified["integrity_verified"]
    assert verified["blockchain_sha256"] == collection["result"]["sha256"]
    assert not verified["assurance_granted"]

    print("[PASS] Scheduled evidence independently verified")
    print("[PASS] Blockchain digest matches collection digest")

    print("Evidence ID:", evidence_id)

finally:
    request("/api/auth/logout", {}, token)

print("[PASS] Automation API acceptance completed")
