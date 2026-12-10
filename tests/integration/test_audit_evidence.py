from app.core.database import connect
from app.services.audit.evidence import (
    evidence_digest,
    collect_evidence,
    get_evidence,
    list_evidence,
)


def november_period():

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT id
                FROM reporting_periods
                WHERE start_date = '2026-11-01'
                ORDER BY id
                LIMIT 1
            """)

            return cur.fetchone()[0]


def test_canonical_hash():
    assert evidence_digest({"a": 1, "b": 2}) == (
        evidence_digest({"b": 2, "a": 1})
    )


def test_modified_evidence_changes_hash():
    assert evidence_digest({"quantity": 1000}) != (
        evidence_digest({"quantity": 1500})
    )


def test_collect_actual_evidence():

    period = november_period()

    result = collect_evidence(
        period, "USER-SUSTAINABILITY"
    )

    record = result["snapshot"]
    evidence = record["evidence"]

    assert evidence["period"]["id"] == period

    assert evidence["activity_records"]

    assert evidence["scope3_estimates"]

    assert float(
        evidence["emissions"]["scope2_tco2e"]
    ) == 500.0

    assert evidence["emissions"]["credit_deductions_applied"] is False

    assert record["content_sha256"] == (
        evidence_digest(evidence)
    )


def test_duplicate_snapshot_prevention():

    period = november_period()

    first = collect_evidence(
        period, "USER-SUSTAINABILITY"
    )

    second = collect_evidence(
        period, "USER-SUSTAINABILITY"
    )

    assert first["snapshot"]["id"] == second["snapshot"]["id"]

    assert second["created"] is False


def test_snapshot_retrieval():

    period = november_period()

    result = collect_evidence(
        period, "USER-SUSTAINABILITY"
    )["snapshot"]

    retrieved = get_evidence(period, result["id"])

    assert retrieved["content_sha256"] == (
        result["content_sha256"]
    )

    assert any(
        record["id"] == result["id"]
        for record in list_evidence(period)
    )


def test_cross_period_snapshot_isolation():

    period = november_period()

    result = collect_evidence(
        period, "USER-SUSTAINABILITY"
    )["snapshot"]

    assert get_evidence(
        "NONEXISTENT-PERIOD", result["id"]
    ) is None
