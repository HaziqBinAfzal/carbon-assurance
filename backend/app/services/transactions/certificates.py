"""Validate the certificate assigned to a Fabric signing identity."""

import hashlib
import hmac
import ssl
from pathlib import Path


def certificate_fingerprint(msp_path):
    directory = Path(msp_path) / "signcerts"

    certificates = [
        path for path in directory.iterdir()
        if path.is_file() and not path.is_symlink()
    ]

    if len(certificates) != 1:
        raise ValueError("Exactly one signing certificate required")

    certificate = certificates[0].read_text()
    der = ssl.PEM_cert_to_DER_cert(certificate)

    return hashlib.sha256(der).hexdigest()


def verify_certificate(msp_path, expected):
    if not isinstance(expected, str):
        raise PermissionError("Certificate pin missing")

    try:
        actual = certificate_fingerprint(msp_path)
    except (OSError, ValueError) as exc:
        raise PermissionError("Invalid signing certificate") from exc

    if not hmac.compare_digest(actual, expected.strip()):
        raise PermissionError("Signing certificate mismatch")

    return True
