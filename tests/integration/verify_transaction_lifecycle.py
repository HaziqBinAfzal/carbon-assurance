import getpass
import hashlib
import json
import subprocess
import time
import urllib.request
import urllib.error
import uuid

BASE = "http://127.0.0.1:18081"
COMPOSE = ["bash", "scripts/compose-full.sh"]

RUN = uuid.uuid4().hex[:12].upper()
PROJECT = f"DEMO-PROJECT-{RUN}"
UNIT = f"DEMO-UNIT-{RUN}"
CREDIT = f"DEMO-CREDIT-{RUN}"
VERIFICATION = f"DEMO-VERIFICATION-{RUN}"
REGISTRY = "DEMO-REGISTRY"
REGISTRY_CREDIT = f"DEMO-REGISTRY-{RUN}"
STANDARD = f"DEMO-STANDARD-{RUN}"
VINTAGE = "2027"

EVIDENCE = hashlib.sha256(
    f"Controlled examination evidence {RUN}".encode()
).hexdigest()

tokens = {}


def request(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers=headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        raw = error.read()
        return error.code, json.loads(raw) if raw else {}


def login(alias):
    password = getpass.getpass(f"Password for {alias}: ")

    status, result = request(
        "POST",
        "/api/auth/login",
        {
            "email": f"{alias}@carbon-assurance.invalid",
            "password": password,
        },
    )

    assert status == 200, (alias, status, result)

    token = result.get("access_token") or result.get("token")
    assert token, "Login response has no token"

    print("[PASS] Authenticated:", alias)

    return token


def operator_identity(alias):
    return subprocess.check_output(
        COMPOSE + [
            "exec", "-T", "postgres",
            "psql", "-X", "-U", "carbon",
            "-d", "carbon_assurance", "-Atc",
            "SELECT fabric_identity "
            "FROM assurance.blockchain_identities "
            f"WHERE signer_alias = '{alias}'",
        ],
        text=True,
        stdin=subprocess.DEVNULL,
    ).strip()


def register_standard():
    output = subprocess.check_output(
        COMPOSE + [
            "exec", "-T",
            "-e", "FABRIC_MSP_ID=Org2MSP",
            "-e", "FABRIC_MSP_PATH=/opt/fabric-signers/verifier/msp",
            "-e", "FABRIC_PEER_ENDPOINT=peer0.org2.example.com:9051",
            "-e", "FABRIC_PEER_NAME=peer0.org2.example.com",
            "-e", "FABRIC_TLS_CERT=/opt/carbon-gateway/peer-tls.pem",
            "-e", "FABRIC_CHANNEL=carbon-assurance",
            "-e", "FABRIC_CHAINCODE=carbon",
            "blockchain-signer",
            "/opt/carbon-gateway/carbon-gateway",
            "standard", STANDARD, "1000000", EVIDENCE,
        ],
        text=True,
        stdin=subprocess.DEVNULL,
    )

    receipt = json.loads(output)

    assert receipt.get("status") == "VALID", receipt

    print("[PASS] Controlled verification standard registered")


def submit(alias, operation, arguments, key=None):
    body = {
        "operation": operation,
        "arguments": arguments,
        "idempotency_key": key or str(uuid.uuid4()),
    }

    status, result = request(
        "POST",
        "/api/blockchain/transactions",
        body,
        tokens[alias],
    )

    assert status == 202, (operation, status, result)

    request_id = result.get("id") or result.get("request_id")

    assert request_id, result

    return request_id


def wait(request_id, alias):
    deadline = time.monotonic() + 180

    while time.monotonic() < deadline:
        status, result = request(
            "GET",
            f"/api/blockchain/transactions/{request_id}",
            token=tokens[alias],
        )

        assert status == 200, (status, result)

        record = result.get("request", result)
        state = record.get("status")

        if state in ("committed", "rejected", "review_required"):
            return record

        time.sleep(2)

    raise TimeoutError(request_id)


def execute(alias, operation, arguments):
    request_id = submit(alias, operation, arguments)
    result = wait(request_id, alias)

    assert result["status"] == "committed", result
    assert result.get("transaction_id"), result

    print(
        "[PASS]", operation,
        result["transaction_id"]
    )

    return result


try:
    print("===== AUTHENTICATION =====")

    for alias in (
        "operator-a", "operator-b", "verifier", "registry"
    ):
        tokens[alias] = login(alias)

    print("===== SIGNING AUTHORIZATION =====")

    status, _ = request(
        "POST",
        "/api/blockchain/transactions",
        {
            "operation": "issue",
            "arguments": [
                CREDIT, VERIFICATION,
                REGISTRY, REGISTRY_CREDIT
            ],
            "idempotency_key": str(uuid.uuid4()),
        },
    )

    assert status == 401, status

    print("[PASS] Anonymous signing rejected")

    status, result = request(
        "POST",
        "/api/blockchain/transactions",
        {
            "operation": "issue",
            "arguments": [
                CREDIT, VERIFICATION,
                REGISTRY, REGISTRY_CREDIT
            ],
            "idempotency_key": str(uuid.uuid4()),
        },
        tokens["verifier"],
    )

    assert status in (400, 403, 422), (status, result)

    print("[PASS] Unauthorized signing role rejected")

    operator_a = operator_identity("operator-a")
    operator_b = operator_identity("operator-b")

    assert operator_a and operator_b
    assert operator_a != operator_b

    print("===== CONTROLLED STANDARD =====")

    register_standard()

    print("===== VERIFICATION =====")

    execute(
        "verifier",
        "verification",
        [
            VERIFICATION, operator_a, PROJECT,
            VINTAGE, UNIT, STANDARD,
            EVIDENCE, "100000", "true",
        ],
    )

    print("===== REGISTRY =====")

    execute(
        "registry",
        "registry",
        [
            REGISTRY, REGISTRY_CREDIT,
            PROJECT, VINTAGE, UNIT,
            EVIDENCE, "ELIGIBLE",
        ],
    )

    print("===== ISSUANCE AND IDEMPOTENCY =====")

    key = str(uuid.uuid4())

    arguments = [
        CREDIT, VERIFICATION,
        REGISTRY, REGISTRY_CREDIT,
    ]

    first = submit("operator-a", "issue", arguments, key)
    second = submit("operator-a", "issue", arguments, key)

    assert first == second

    print("[PASS] Duplicate API request reused original ID")

    result = wait(first, "operator-a")

    assert result["status"] == "committed", result
    assert result.get("transaction_id"), result

    print("[PASS] Credit issued:", CREDIT)

    print("===== TRANSFER =====")

    execute(
        "operator-a",
        "transfer",
        [CREDIT, operator_b],
    )

    print("===== RETIREMENT =====")

    execute(
        "operator-b",
        "retire",
        [CREDIT, "Controlled examination demonstration"],
    )

    print("===== LIFECYCLE COMPLETED =====")
    print("Credit:", CREDIT)
    print("Project:", PROJECT)
    print("Unit:", UNIT)
    print("Evidence SHA256:", EVIDENCE)

finally:
    for token in tokens.values():
        try:
            request("POST", "/api/auth/logout", token=token)
        except Exception:
            pass
