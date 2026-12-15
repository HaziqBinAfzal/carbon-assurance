"""Public-key verification for audit endpoints."""

import os
from pathlib import Path

from app.services.audit.signatures import load_private_key


def verification_public_key():
    if (
        "VERIDIAN_ASSURANCE_KEY_ID" in os.environ
        or Path("/run/assurance-trust/public.pem").exists()
    ):
        from app.services.intelligence.assurance_workflow import (
            load_trusted_public_key,
        )
        return load_trusted_public_key()

    return load_private_key().public_key()
