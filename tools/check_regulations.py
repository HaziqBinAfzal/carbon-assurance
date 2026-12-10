import hashlib
import json
import subprocess
import urllib.request

from datetime import datetime, timezone

from app.services.compliance.register import SOURCES
from app.core.outbound_http import (
    REGULATORY_DESTINATIONS,
    open_authorized,
)


def check(source):

    request = urllib.request.Request(
        source["url"],
        headers={
            "User-Agent": "CarbonAssuranceAcademicDemo/1.0",
            "Accept": "text/html",
        },
    )

    try:

        with open_authorized(
            request,
            REGULATORY_DESTINATIONS,
            timeout=20,
        ) as response:

            if response.status != 200:
                raise ValueError(
                    f"HTTP {response.status}: "
                    "Regulatory document not retrieved"
                )

            content = response.read(10_000_001)

            if len(content) > 10_000_000:
                raise ValueError("Source exceeds size limit")

            if len(content) < 1000:
                raise ValueError("Unexpectedly short response")

            lower = content.lower()

            if any(marker in lower for marker in (
                b"request rate threshold exceeded",
                b"your request originates from an undeclared",
                b"verify you are human",
                b"captcha challenge",
            )):
                raise ValueError("Source returned access challenge")

            return {
                "digest": hashlib.sha256(content).hexdigest(),
                "detail": (
                    f"HTTP {response.status}; "
                    f"{len(content)} bytes; "
                    f"{response.geturl()}"
                ),
            }

    except Exception as error:

        return {
            "digest": None,
            "detail": f"{type(error).__name__}: {error}",
        }


def main():

    observations = []

    for source_id, source in SOURCES.items():

        result = check(source)

        observations.append({
            "source_id": source_id,
            **result,
        })

    process = subprocess.run(
        [
            "docker", "compose", "exec", "-T", "app",
            "python", "-c",
            (
                "import sys,json;"
                "from app.services.compliance.monitor "
                "import record_observation;"
                "rows=json.load(sys.stdin);"
                "print(json.dumps(["
                "record_observation("
                "r['source_id'],r['digest'],r['detail']) "
                "for r in rows],default=str))"
            ),
        ],
        input=json.dumps(observations),
        text=True,
        capture_output=True,
        check=True,
    )

    print(json.dumps({
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "observations": json.loads(process.stdout),
        "interpretation": (
            "Source changes are review signals, "
            "not confirmed legal amendments."
        ),
    }, indent=2))


if __name__ == "__main__":
    main()
