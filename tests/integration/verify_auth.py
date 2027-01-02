import json
from getpass import getpass
from urllib.request import Request, urlopen
from urllib.error import HTTPError


BASE = "http://127.0.0.1:18081"


def request(path, method="GET", payload=None, token=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    body = (
        json.dumps(payload).encode()
        if payload is not None
        else None
    )

    req = Request(
        BASE + path,
        data=body,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(req, timeout=15) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


email = input("Administrator email: ").strip()
password = getpass("Administrator password: ")

status, _ = request("/api/auth/me")
assert status == 401
print("[PASS] Anonymous access rejected")

status, _ = request(
    "/api/auth/login",
    "POST",
    {
        "email": email,
        "password": password + "incorrect",
    },
)
assert status == 401
print("[PASS] Incorrect password rejected")

status, result = request(
    "/api/auth/login",
    "POST",
    {"email": email, "password": password},
)
assert status == 200, result

token = result["access_token"]
print("[PASS] Valid credentials accepted")

status, profile = request(
    "/api/auth/me",
    token=token,
)
assert status == 200
assert profile["role"] == "administrator"
assert "password_hash" not in profile
print("[PASS] Authenticated profile accessible")
print("[PASS] Password hash not exposed")

status, _ = request(
    "/api/auth/me",
    token="invalid-token",
)
assert status == 401
print("[PASS] Invalid token rejected")

status, _ = request(
    "/api/auth/logout",
    "POST",
    token=token,
)
assert status == 200
print("[PASS] Logout successful")

status, _ = request(
    "/api/auth/me",
    token=token,
)
assert status == 401
print("[PASS] Revoked session rejected")

print("\n[PASS] All eight authentication checks completed")
