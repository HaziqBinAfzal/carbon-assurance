"""Restricted HTTP transport for internal application services."""

import urllib.request
from urllib.parse import urlsplit


ALLOWED_DESTINATIONS = {
    ("intelligence", 8090),
    ("influxdb", 8086),
    ("host.docker.internal", 11434),
}


class UnsafeInternalURL(ValueError):
    """An internal request violates the transport policy."""


class NoRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        raise UnsafeInternalURL(
            "Internal HTTP redirects are prohibited"
        )


def validate_internal_url(url):
    try:
        parsed = urlsplit(url)

        destination = (
            parsed.hostname,
            parsed.port or (
                443 if parsed.scheme == "https" else 80
            ),
        )

        if destination == ("host.docker.internal", 11434) and (
            url != "http://host.docker.internal:11434/api/generate"
        ):
            raise UnsafeInternalURL("Only the fixed Ollama generation URL is permitted")

        if (
            parsed.scheme not in ("http", "https")
            or destination not in ALLOWED_DESTINATIONS
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
            or any(ord(c) < 32 for c in url)
        ):
            raise UnsafeInternalURL(
                "Internal HTTP destination is prohibited"
            )

    except ValueError as exc:
        raise UnsafeInternalURL(
            "Invalid internal HTTP destination"
        ) from exc

    return url


def internal_urlopen(request, *, timeout):
    url = (
        request.full_url
        if isinstance(request, urllib.request.Request)
        else request
    )

    validate_internal_url(url)

    if url == "http://host.docker.internal:11434/api/generate" and (
        not isinstance(request, urllib.request.Request)
        or request.get_method() != "POST"
    ):
        raise UnsafeInternalURL("Ollama requires a POST request")

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        NoRedirect(),
    )

    return opener.open(request, timeout=timeout)
