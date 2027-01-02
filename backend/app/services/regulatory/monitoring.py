"""Official regulatory source retrieval and change detection."""

import hashlib
import urllib.request
import urllib.error

from datetime import datetime, timezone
from urllib.parse import urlparse

ALLOWED_HOSTS = {
    "www.sec.gov",
    "sec.gov",
    "eur-lex.europa.eu",
    "ghgprotocol.org",
    "www.ghgprotocol.org",
    "www.fsb-tcfd.org",
    "fsb-tcfd.org",
}

MAX_BYTES = 20 * 1024 * 1024


def validate_url(url):
    parsed = urlparse(url)

    if (
        parsed.scheme != "https"
        or parsed.hostname not in ALLOWED_HOSTS
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
    ):
        raise ValueError("Unapproved regulatory source")


class RestrictedRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        validate_url(newurl)

        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )


def _check_source(url, previous_hash=None):
    validate_url(url)

    checked_at = datetime.now(timezone.utc)

    opener = urllib.request.build_opener(
        RestrictedRedirect()
    )

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "CarbonAssurance-Educational-Monitor/1.0",
            "Accept": "text/html,application/pdf,application/xml",
        },
    )

    try:
        with opener.open(request, timeout=20) as response:
            if response.status != 200:
                return {
                    "checked_at": checked_at,
                    "http_status": response.status,
                    "sha256": previous_hash,
                    "status": "retrieval_incomplete",
                    "retrieval_successful": False,
                }

            content = response.read(MAX_BYTES + 1)

            if not content or len(content) > MAX_BYTES:
                raise ValueError("Unsupported source size")

            digest = hashlib.sha256(content).hexdigest()

            status = (
                "baseline_created"
                if not previous_hash
                else "unchanged"
                if digest == previous_hash.strip()
                else "content_changed"
            )

            return {
                "checked_at": checked_at,
                "http_status": response.status,
                "sha256": digest,
                "status": status,
                "retrieval_successful": True,
            }

    except urllib.error.HTTPError as exc:
        http_status = exc.code

    except (OSError, ValueError):
        http_status = None

    return {
        "checked_at": checked_at,
        "http_status": http_status,
        "sha256": previous_hash,
        "status": "retrieval_failed",
        "retrieval_successful": False,
    }


def check_source(url, previous_hash=None):
    result = _check_source(url, previous_hash)
    # Retry transient HTTP responses once, without changing the source identity.
    if result["http_status"] in {202, 429, 502, 503, 504}:
        import time
        time.sleep(2)
        result = _check_source(url, previous_hash)
    return result
