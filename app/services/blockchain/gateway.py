import httpx


SOCKET_PATH = "/run/carbon-fabric/gateway.sock"


class GatewayUnavailable(Exception):
    pass


class GatewayQueryFailed(Exception):
    pass


def gateway_get(path: str, registry: str = "org1"):
    if registry not in {"org1", "org2"}:
        raise ValueError("Invalid registry")

    transport = httpx.HTTPTransport(
        uds=SOCKET_PATH,
        retries=0,
    )

    try:
        with httpx.Client(
            transport=transport,
            base_url="http://carbon-gateway",
            timeout=httpx.Timeout(
                35.0,
                connect=3.0,
            ),
            trust_env=False,
            follow_redirects=False,
        ) as client:

            response = client.get(
                path,
                params={"registry": registry},
            )

    except httpx.RequestError as exc:
        raise GatewayUnavailable(
            "Blockchain gateway unavailable"
        ) from exc

    if response.status_code == 503:
        raise GatewayUnavailable(
            "Blockchain service unavailable"
        )

    if response.status_code != 200:
        raise GatewayQueryFailed(
            "Blockchain query unsuccessful"
        )

    try:
        return response.json()

    except ValueError as exc:
        raise GatewayQueryFailed(
            "Invalid blockchain response"
        ) from exc
