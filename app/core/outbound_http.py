"""Explicit destination policies for outbound HTTP requests."""

import urllib.error
import urllib.request

from urllib.parse import urlsplit


INTERNAL_DESTINATIONS = frozenset({
    ("http", "influxdb", 8086),
})

REGULATORY_DESTINATIONS = frozenset({
    ("https", "www.sec.gov", 443),
    ("https", "eur-lex.europa.eu", 443),
})


def validate_destination(url, allowed_destinations):
    if not isinstance(url, str):
        raise ValueError("URL must be a string")

    if any(ord(char) <= 32 or ord(char) == 127 for char in url):
        raise ValueError("Invalid characters in URL")

    if "\\" in url:
        raise ValueError("Backslashes are prohibited")

    parsed = urlsplit(url)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Unsupported URL scheme")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URL credentials are prohibited")

    if parsed.fragment:
        raise ValueError("URL fragments are prohibited")

    port = parsed.port

    if port is None:
        port = 443 if parsed.scheme == "https" else 80

    destination = (
        parsed.scheme,
        parsed.hostname,
        port,
    )

    if destination not in allowed_destinations:
        raise ValueError("Outbound destination not authorized")

    return destination


class RejectRedirects(urllib.request.HTTPRedirectHandler):
    """Prevent requests from leaving the authorized destination."""

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        raise urllib.error.HTTPError(
            req.full_url,
            code,
            "Outbound redirects are prohibited",
            headers,
            fp,
        )


def open_authorized(request, allowed_destinations, *, timeout):
    validate_destination(
        request.full_url,
        allowed_destinations,
    )

    if not 0 < timeout <= 60:
        raise ValueError("Invalid request timeout")

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        RejectRedirects(),
    )

    return opener.open(request, timeout=timeout)
