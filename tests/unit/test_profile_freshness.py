from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.services.audit.evidence import evidence_digest
from app.services.compliance.assessment import assess_period

STAMP = datetime(2026, 12, 14, tzinfo=timezone.utc)
LATER = datetime(2026, 12, 15, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "captured,current,valid,expected",
    [
        (STAMP, STAMP, True, "CURRENT"),
        (STAMP, LATER, True, "STALE"),
        (None, STAMP, True, "STALE"),
        (STAMP, None, True, "STALE"),
        (None, None, True, "NO_PROFILE"),
        (STAMP, STAMP, False, "UNAVAILABLE"),
    ],
)
def test_profile_freshness(captured, current, valid, expected):
    evidence = {
        "activity_records": [],
        "regulatory_profile": (
            {"updated_at": str(captured)}
            if captured else None
        ),
    }

    snapshot = {
        "id": "TEST-SNAPSHOT",
        "evidence": evidence,
        "content_sha256": (
            evidence_digest(evidence)
            if valid else "invalid"
        ),
        "created_at": STAMP,
    }

    with patch(
        "app.services.compliance.assessment.connect"
    ) as connect:
        cursor = MagicMock()
        connection = connect.return_value.__enter__.return_value
        connection.cursor.return_value.__enter__.return_value = cursor

        cursor.fetchone.side_effect = [
            snapshot,
            {"updated_at": current} if current else None,
        ]

        result = assess_period("TEST-PERIOD")

    assert result["regulatory_profile_freshness"] == expected
    assert result["fresh_snapshot_required"] == (
        expected == "STALE"
    )
    assert result["current_regulatory_assessment_available"] == (
        expected == "CURRENT"
    )
    assert result["legal_compliance"] == "NOT_DETERMINED"
