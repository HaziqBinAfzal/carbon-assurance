import sys

from copy import deepcopy
from pathlib import Path

import pytest

from app.core.database import connect

from app.services.audit.evidence import evidence_digest

from app.services.audit.signatures import load_private_key

from app.services.reporting.archive import (
    archive_report,
    verify_report,
    get_report,
    list_reports,
)

from app.services.reporting.pdf_export import generate_pdf


security_tests = Path(__file__).resolve().parents[1] / "security"

if str(security_tests) not in sys.path:
    sys.path.insert(0, str(security_tests))

from test_authorization import role_client


@pytest.fixture
def record():

    return archive_report(
        "2026-11",
        "USER-SUSTAINABILITY",
    )["record"]


def test_archived_signature(record):

    assert verify_report(
        record,
        load_private_key().public_key(),
    )


def test_duplicate_report_reused(record):

    result = archive_report(
        "2026-11",
        "USER-SUSTAINABILITY",
        record["snapshot_id"],
    )

    assert not result["created"]
    assert result["record"] == record


def test_report_retrieval(record):

    assert get_report(
        "2026-11", record["id"]
    ) == record


def test_report_list(record):

    assert any(
        item["id"] == record["id"]
        for item in list_reports("2026-11")
    )


def test_report_tampering(record):

    modified = deepcopy(record)

    modified["report"]["ghg_protocol"][
        "scope2_tco2e"
    ] = "400"

    assert not verify_report(
        modified,
        load_private_key().public_key(),
    )


def test_recalculated_report_hash_rejected(record):

    modified = deepcopy(record)

    modified["report"]["ghg_protocol"][
        "scope2_tco2e"
    ] = "400"

    modified["report_sha256"] = evidence_digest(
        modified["report"]
    )

    modified["id"] = (
        "RPT-" + modified["report_sha256"]
    )

    assert not verify_report(
        modified,
        load_private_key().public_key(),
    )


def test_pdf_generation(record):

    pdf = generate_pdf(record)

    assert pdf.startswith(b"%PDF-")

    assert len(pdf) > 2000


def test_cross_period_archive_isolation(record):

    assert get_report(
        "2026-10", record["id"]
    ) is None


def test_auditor_pdf_download(role_client, record):

    client, _ = role_client("auditor")

    response = client.get(
        f"/api/periods/2026-11/reports/"
        f"{record['id']}/download/pdf"
    )

    assert response.status_code == 200

    assert response.content.startswith(b"%PDF-")

    assert "attachment" in response.headers[
        "content-disposition"
    ]


def test_auditor_json_download(role_client, record):

    client, _ = role_client("auditor")

    response = client.get(
        f"/api/periods/2026-11/reports/"
        f"{record['id']}/download/json"
    )

    assert response.status_code == 200

    assert verify_report(
        response.json(),
        load_private_key().public_key(),
    )


def test_auditor_cannot_archive(role_client):

    client, _ = role_client("auditor")

    response = client.post(
        "/api/periods/2026-11/reports/archive",
        headers={
            "Origin": "http://127.0.0.1:18175"
        },
    )

    assert response.status_code == 403


def test_auditor_period_isolation(role_client):

    client, _ = role_client("auditor")

    assert client.get(
        "/api/periods/2026-10/reports"
    ).status_code == 403


def test_pdf_download_audit(role_client, record):

    client, _ = role_client("auditor")

    session = client.get("/api/auth/me").json()

    user = session.get("user", session)

    actor = user["id"]

    def count():

        with connect() as conn:
            with conn.cursor() as cur:

                cur.execute("""
                    SELECT COUNT(*)
                    FROM audit_events
                    WHERE actor_id = %s
                      AND resource = %s
                      AND event_type = 'disclosure_pdf_download'
                      AND outcome = 'success'
                """, (actor, record["id"]))

                return cur.fetchone()[0]

    before = count()

    response = client.get(
        f"/api/periods/2026-11/reports/"
        f"{record['id']}/download/pdf"
    )

    assert response.status_code == 200

    assert count() == before + 1
