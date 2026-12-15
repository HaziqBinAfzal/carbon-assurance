"""Fetch official regulatory sources and record changes."""

import hashlib
import urllib.request

from app.core.outbound_http import (
    open_authorized,
    REGULATORY_DESTINATIONS,
)
from app.services.compliance.register import SOURCES
from app.services.compliance.monitor import record_observation

MAX_BYTES = 5 * 1024 * 1024


def check_source(source_id):
    source = SOURCES[source_id]

    request = urllib.request.Request(
        source["url"],
        headers={
            "User-Agent": "VERIDIAN Research Monitor/1.0",
            "Accept": "text/html,application/xhtml+xml",
        },
        method="GET",
    )

    try:
        with open_authorized(
            request,
            REGULATORY_DESTINATIONS,
            timeout=20,
        ) as response:
            content = response.read(MAX_BYTES + 1)

        if not content or len(content) > MAX_BYTES:
            raise ValueError("Invalid source response size")

        digest = hashlib.sha256(content).hexdigest()
        detail = "Official source retrieved"

    except (OSError, ValueError) as error:
        digest = None
        detail = f"Retrieval failed: {type(error).__name__}"

    return record_observation(source_id, digest, detail)


def check_all():
    return {
        source_id: check_source(source_id)
        for source_id in SOURCES
    }


if __name__ == "__main__":
    import json
    print(json.dumps(check_all(), default=str, indent=2))
