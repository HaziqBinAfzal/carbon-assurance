import unittest

from app.core.internal_http import (
    validate_internal_url,
    UnsafeInternalURL,
    NoRedirect,
)


class InternalHTTPTests(unittest.TestCase):

    def test_intelligence(self):
        validate_internal_url(
            "http://intelligence:8090/health"
        )

    def test_influxdb(self):
        validate_internal_url(
            "http://influxdb:8086/api/v2/query"
        )

    def test_file_scheme(self):
        with self.assertRaises(UnsafeInternalURL):
            validate_internal_url("file:///etc/passwd")

    def test_external_host(self):
        with self.assertRaises(UnsafeInternalURL):
            validate_internal_url("https://example.com")

    def test_metadata_endpoint(self):
        with self.assertRaises(UnsafeInternalURL):
            validate_internal_url(
                "http://169.254.169.254/latest/meta-data"
            )

    def test_wrong_port(self):
        with self.assertRaises(UnsafeInternalURL):
            validate_internal_url("http://intelligence:22")

    def test_embedded_credentials(self):
        with self.assertRaises(UnsafeInternalURL):
            validate_internal_url(
                "http://user:password@intelligence:8090"
            )

    def test_redirect(self):
        with self.assertRaises(UnsafeInternalURL):
            NoRedirect().redirect_request(
                None, None, 302, "", {},
                "https://example.com"
            )

    def test_hostname_confusion(self):
        with self.assertRaises(UnsafeInternalURL):
            validate_internal_url(
                "http://intelligence.example.com:8090"
            )

    def test_control_characters(self):
        with self.assertRaises(UnsafeInternalURL):
            validate_internal_url(
                "http://intelligence:8090/\nhealth"
            )
