import sys

from pathlib import Path

import pytest

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import connect

from app.services.audit.evidence import collect_evidence

from app.services.audit.signatures import (
    sign_snapshot,
    verify_package,
    load_private_key,
)


security_tests = Path(__file__).resolve().parents[1] / "security"

if str(security_tests) not in sys.path:
    sys.path.insert(0, str(security_tests))

from test_authorization import role_client


@pytest.fixture
def periods():

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT start_date, id
                FROM reporting_periods
                WHERE start_date IN (
                    '2026-10-01',
                    '2026-11-01'
                )
                ORDER BY start_date
            """)

            rows = cur.fetchall()

    return {
        str(date): period_id
        for date, period_id in rows
    }


@pytest.fixture
def signed_records(periods):

    records = {}

    for month, period in periods.items():

        snapshot = collect_evidence(
            period,
            "USER-SUSTAINABILITY",
        )["snapshot"]

        sign_snapshot(
            period,
            snapshot["id"],
            "USER-SUSTAINABILITY",
        )

        records[month] = {
            "period": period,
            "snapshot": snapshot["id"],
        }

    return records


def route(record, suffix=""):

    return (
        f"/api/periods/{record['period']}"
        f"/evidence/{record['snapshot']}{suffix}"
    )


def test_auditor_can_download_assigned_evidence(
    role_client, signed_records
):

    client, _ = role_client("auditor")

    record = signed_records["2026-11-01"]

    response = client.get(
        route(record, "/download")
    )

    assert response.status_code == 200

    assert "attachment" in response.headers[
        "content-disposition"
    ]

    assert response.headers["cache-control"] == "no-store"

    assert verify_package(
        response.json(),
        load_private_key().public_key(),
    )["verified"]


def test_auditor_cannot_access_unassigned_period(
    role_client, signed_records
):

    client, _ = role_client("auditor")

    record = signed_records["2026-10-01"]

    for suffix in ("", "/signed", "/download"):

        response = client.get(
            route(record, suffix)
        )

        assert response.status_code == 403


def test_auditor_cannot_list_unassigned_evidence(
    role_client, periods
):

    client, _ = role_client("auditor")

    period = periods["2026-10-01"]

    assert client.get(
        f"/api/periods/{period}/evidence"
    ).status_code == 403


def test_anonymous_download_blocked(signed_records):

    client = TestClient(app)

    record = signed_records["2026-11-01"]

    assert client.get(
        route(record, "/download")
    ).status_code == 401


def test_auditor_cannot_sign(
    role_client, signed_records
):

    client, _ = role_client("auditor")

    record = signed_records["2026-11-01"]

    response = client.post(
        route(record, "/sign"),
        headers={
            "Origin": "http://127.0.0.1:18175"
        },
    )

    assert response.status_code == 403


def test_auditor_cannot_capture(
    role_client, periods
):

    client, _ = role_client("auditor")

    period = periods["2026-11-01"]

    response = client.post(
        f"/api/periods/{period}/evidence",
        headers={
            "Origin": "http://127.0.0.1:18175"
        },
    )

    assert response.status_code == 403


def test_cross_period_snapshot_reference_blocked(
    role_client, signed_records
):

    client, _ = role_client("auditor")

    record = {
        "period": signed_records["2026-11-01"]["period"],
        "snapshot": signed_records["2026-10-01"]["snapshot"],
    }

    assert client.get(
        route(record, "/download")
    ).status_code == 404


@pytest.mark.parametrize(
    "role", ["sustainability", "verifier"]
)
def test_authorized_download(
    role_client, signed_records, role
):

    client, _ = role_client(role)

    response = client.get(
        route(
            signed_records["2026-11-01"],
            "/download",
        )
    )

    assert response.status_code == 200


def test_download_audit_event(
    role_client, signed_records
):

    client, _ = role_client("auditor")

    session = client.get("/api/auth/me")

    assert session.status_code == 200

    user = session.json()

    user = user.get("user", user)

    assert user["role"] == "auditor"

    actor_id = user["id"]

    record = signed_records["2026-11-01"]

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT COUNT(*)
                FROM audit_events
                WHERE actor_id = %s
                  AND event_type = 'signed_evidence_download'
                  AND resource = %s
                  AND outcome = 'success'
            """, (actor_id, record["snapshot"]),)

            before = cur.fetchone()[0]

    assert client.get(
        route(record, "/download")
    ).status_code == 200

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT COUNT(*)
                FROM audit_events
                WHERE actor_id = %s
                  AND event_type = 'signed_evidence_download'
                  AND resource = %s
                  AND outcome = 'success'
            """, (actor_id, record["snapshot"]),)

            assert cur.fetchone()[0] == before + 1
