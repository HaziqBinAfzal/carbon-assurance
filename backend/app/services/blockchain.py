"""Native Fabric Gateway integration."""

import json
import os
import subprocess


class BlockchainUnavailable(Exception):
    pass


class BlockchainQueryFailed(Exception):
    pass


def query_blockchain(operation: str, *arguments: str):
    allowed = {
        "read",
        "history",
        "duplicate",
        "registry-conflicts",
        "read-anchor",
    }

    if operation not in allowed:
        raise ValueError("Unsupported blockchain operation")

    binary = os.environ.get(
        "FABRIC_GATEWAY_BINARY",
        "/opt/carbon-gateway/carbon-gateway",
    )

    try:
        result = subprocess.run(
            [binary, operation, *arguments],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BlockchainUnavailable(
            "Fabric gateway unavailable"
        ) from exc

    if result.returncode != 0:
        raise BlockchainQueryFailed(
            "Fabric query unsuccessful"
        )

    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise BlockchainUnavailable(
            "Invalid Fabric response"
        ) from exc
