import urllib.error
import urllib.request

import pytest

from app.core.outbound_http import (
    INTERNAL_DESTINATIONS,
    REGULATORY_DESTINATIONS,
    RejectRedirects,
    open_authorized,
    validate_destination,
)


@pytest.mark.parametrize("url", [
    "https://www.sec.gov/rules",
    "https://eur-lex.europa.eu/legal-content/",
    "https://www.sec.gov:443/rules",
])
def test_authorized_regulatory_destination(url):
    assert validate_destination(
        url, REGULATORY_DESTINATIONS
    )[0] == "https"


@pytest.mark.parametrize("url", [
    "file:///etc/passwd",
    "ftp://www.sec.gov/document",
    "http://www.sec.gov/document",
    "https://localhost/document",
    "https://127.0.0.1/document",
    "https://169.254.169.254/document",
    "https://www.sec.gov.example.com/document",
    "https://www.sec.gov@localhost/document",
    "https://user:password@www.sec.gov/document",
    "https://www.sec.gov:8443/document",
    "https://www.sec.gov:0/document",
    "https://www.sec.gov/document#fragment",
    "https://www.sec.gov\\@localhost/document",
    "https://www.sec.gov/\ninvalid",
])
def test_unauthorized_regulatory_destination(url):
    with pytest.raises(ValueError):
        validate_destination(
            url, REGULATORY_DESTINATIONS
        )


def test_authorized_internal_destination():
    assert validate_destination(
        "http://influxdb:8086/api/v2/write",
        INTERNAL_DESTINATIONS,
    ) == ("http", "influxdb", 8086)


@pytest.mark.parametrize("url", [
    "http://influxdb:8087/api/v2/write",
    "http://postgres:5432/",
    "http://localhost:8086/",
    "https://www.sec.gov/",
])
def test_internal_destination_isolation(url):
    with pytest.raises(ValueError):
        validate_destination(
            url, INTERNAL_DESTINATIONS
        )


@pytest.mark.parametrize("status", [
    301, 302, 303, 307, 308
])
def test_redirect_rejection(status):
    request = urllib.request.Request(
        "https://www.sec.gov/document"
    )

    with pytest.raises(urllib.error.HTTPError):
        RejectRedirects().redirect_request(
            request,
            None,
            status,
            "Redirect",
            {},
            "http://localhost/",
        )


def test_validation_precedes_network_access(monkeypatch):
    def unexpected_network(*args, **kwargs):
        pytest.fail("Network opener must not be created")

    monkeypatch.setattr(
        urllib.request,
        "build_opener",
        unexpected_network,
    )

    request = urllib.request.Request(
        "http://localhost/"
    )

    with pytest.raises(ValueError):
        open_authorized(
            request,
            REGULATORY_DESTINATIONS,
            timeout=10,
        )


def test_proxy_isolation(monkeypatch):
    class FakeOpener:
        def open(self, request, timeout):
            assert timeout == 10
            return "authorized"

    def build(*handlers):
        assert isinstance(
            handlers[0],
            urllib.request.ProxyHandler,
        )
        assert handlers[0].proxies == {}
        assert isinstance(handlers[1], RejectRedirects)
        return FakeOpener()

    monkeypatch.setattr(
        urllib.request,
        "build_opener",
        build,
    )

    result = open_authorized(
        urllib.request.Request(
            "https://www.sec.gov/document"
        ),
        REGULATORY_DESTINATIONS,
        timeout=10,
    )

    assert result == "authorized"
