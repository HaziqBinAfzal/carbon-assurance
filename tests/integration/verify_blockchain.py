import getpass
import json
import urllib.request
import urllib.error

from pathlib import Path

BASE = "http://127.0.0.1:18081"

def request(path, method="GET", data=None, token=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = "Bearer " + token

    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers=headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())

state = Path.home() / ".local/state/carbon-assurance/recovery"

credits = (state / "credits.txt").read_text().splitlines()

status, _ = request("/api/blockchain/credits/" + credits[0])
assert status == 401
print("[PASS] Anonymous access rejected")

email = input("Administrator email: ")
password = getpass.getpass("Administrator password: ")

status, result = request(
    "/api/auth/login",
    "POST",
    {"email": email, "password": password},
)

del password

assert status == 200, f"Login failed: HTTP {status}"

token = result["access_token"]
evidence = []

try:
    for credit in credits:
        path = "/api/blockchain/credits/" + credit

        status, record = request(path, token=token)

        assert status == 200, (status, record)
        assert record["status"] == "RETIRED"

        status, history = request(
            path + "/history",
            token=token,
        )

        assert status == 200
        assert len(history["transactions"]) == 3

        assert [
            item["credit"]["status"]
            for item in history["transactions"]
        ] == ["RETIRED", "ISSUED", "ISSUED"]

        status, duplicate = request(
            "/api/blockchain/duplicates/check",
            "POST",
            record["unit"],
            token,
        )

        assert status == 200
        assert duplicate["reserved"] is True

        evidence.append({
            "credit": record,
            "history": history,
            "duplicate": duplicate,
        })

        print("[PASS] Ledger, history and duplicate check:", credit)

finally:
    request("/api/auth/logout", "POST", token=token)

output = state / "api-acceptance.json"
output.write_text(json.dumps(evidence, indent=2))

print("[PASS] Authenticated blockchain API acceptance")
print("Evidence:", output)
