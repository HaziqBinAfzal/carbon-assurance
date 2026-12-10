import httpx


WRITE_SOCKET = "/run/carbon-fabric-write/gateway.sock"


def submit_transaction(payload):
    transport = httpx.HTTPTransport(
        uds=WRITE_SOCKET,
        retries=0,
    )

    try:
        with httpx.Client(
            transport=transport,
            base_url="http://carbon-write-gateway",
            timeout=httpx.Timeout(
                85.0,
                connect=3.0,
            ),
            trust_env=False,
            follow_redirects=False,
        ) as client:

            response = client.post(
                "/v1/transactions",
                json=payload,
            )

    except httpx.RequestError:
        return {
            "status": "UNKNOWN",
            "message": (
                "Gateway outcome uncertain. "
                "Reconcile before retrying."
            ),
        }

    try:
        result = response.json()

    except ValueError:
        return {
            "status": "UNKNOWN",
            "message": "Invalid gateway response",
        }

    if not isinstance(result, dict):
        return {
            "status": "UNKNOWN",
            "message": "Invalid gateway response",
        }

    status = result.get("status")

    if (
        response.status_code == 200
        and status == "COMMITTED"
        and result.get("validationCode") == "VALID"
        and isinstance(result.get("transactionId"), str)
        and len(result["transactionId"]) == 64
    ):
        return result

    if response.status_code == 400:
        return {
            "status": "NOT_SUBMITTED",
            "message": result.get(
                "error", "Invalid transaction request"
            ),
        }

    if (
        response.status_code == 422
        and status == "NOT_SUBMITTED"
    ):
        return result

    if response.status_code == 409 and status == "INVALID":
        return result

    if status == "UNKNOWN":
        return result

    return {
        "status": "UNKNOWN",
        "message": "Unexpected gateway outcome",
    }
