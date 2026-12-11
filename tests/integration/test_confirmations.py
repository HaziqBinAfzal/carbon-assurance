"""Real PostgreSQL confirmation security tests."""

import hashlib
import secrets

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest

from psycopg.rows import dict_row

from app.core.database import connect
from app.core.security import hash_password

from app.services.intelligence import confirmations as service

from app.services.intelligence.planner import Intent

from app.services.intelligence.repository import (
    create_session,
    SessionNotFound,
)


RAW = (
    b"facility,period,activity_type,quantity,unit,"
    b"factor_kg_co2e_per_unit,reported_tco2e\n"
    b"Site A,2026-03,electricity,10000,kWh,0.40,3.00\n"
)

INSTRUCTION = "Verify our purchased electricity emissions"
FILENAME = "electricity.csv"


@pytest.fixture(scope="module", autouse=True)
def database_guard():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "veridian_test"


@pytest.fixture
def context():
    owner = f"TEST-{uuid4()}"
    outsider = f"TEST-{uuid4()}"

    password = hash_password(
        secrets.token_urlsafe(32)
    )

    with connect() as conn:
        with conn.cursor() as cur:
            for user_id in (owner, outsider):
                cur.execute("""
                    INSERT INTO users (
                        id, username, display_name,
                        password_hash, role, active
                    )
                    VALUES (
                        %s, %s, %s, %s,
                        'sustainability', TRUE
                    )
                """, (
                    user_id,
                    user_id,
                    "Confirmation test identity",
                    password,
                ))

    session = create_session(
        owner, "Confirmation security test"
    )

    other_session = create_session(
        outsider, "Isolation test"
    )

    return {
        "owner": owner,
        "outsider": outsider,
        "session": session["id"],
        "other_session": other_session["id"],
    }


def issue(ctx, **overrides):
    args = {
        "owner_id": ctx["owner"],
        "session_id": ctx["session"],
        "intent": Intent.SCOPE2,
        "instruction": INSTRUCTION,
        "filename": FILENAME,
        "raw": RAW,
    }

    args.update(overrides)
    return service.issue_confirmation(**args)


def consume(ctx, proposal, **overrides):
    args = {
        "owner_id": ctx["owner"],
        "session_id": ctx["session"],
        "token": proposal["confirmation_token"],
        "instruction": INSTRUCTION,
        "filename": FILENAME,
        "raw": RAW,
    }

    args.update(overrides)
    return service.consume_confirmation(**args)


def record(proposal):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT *
                FROM intelligence_confirmations
                WHERE id = %s
            """, (proposal["confirmation_id"],))

            return cur.fetchone()


def run_count(ctx):
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*)
                FROM intelligence_runs
                WHERE session_id = %s
            """, (ctx["session"],))

            return cur.fetchone()[0]


def test_issue_does_not_execute(context):
    proposal = issue(context)

    assert proposal["execution_authorized"] is False
    assert proposal["status"] == "confirmation_required"
    assert run_count(context) == 0

    stored = record(proposal)

    assert stored["consumed_at"] is None
    assert stored["run_id"] is None

    expected = hashlib.sha256(
        proposal["confirmation_token"].encode("ascii")
    ).hexdigest()

    assert stored["token_sha256"] == expected
    assert stored["token_sha256"] != (
        proposal["confirmation_token"]
    )


def test_successful_execution(context):
    proposal = issue(context)
    result = consume(context, proposal)

    calculation = result["result"]

    assert float(
        calculation["calculated_tco2e"]
    ) == 4.0

    assert float(
        calculation["reported_tco2e"]
    ) == 3.0

    assert run_count(context) == 1

    stored = record(proposal)

    assert stored["consumed_at"] is not None

    assert str(stored["run_id"]) == str(
        result["run_id"]
    )


def test_replay_rejected(context):
    proposal = issue(context)

    consume(context, proposal)

    with pytest.raises(
        service.ConfirmationRejected,
        match="confirmation_already_consumed",
    ):
        consume(context, proposal)

    assert run_count(context) == 1


def test_modified_evidence_rejected(context):
    proposal = issue(context)

    changed = RAW.replace(
        b"10000", b"20000"
    )

    with pytest.raises(
        service.ConfirmationRejected,
        match="confirmation_binding_mismatch",
    ):
        consume(context, proposal, raw=changed)

    assert run_count(context) == 0
    assert record(proposal)["consumed_at"] is None


def test_modified_instruction_rejected(context):
    proposal = issue(context)

    with pytest.raises(
        service.ConfirmationRejected,
        match="confirmation_binding_mismatch",
    ):
        consume(
            context,
            proposal,
            instruction="Verify a different instruction",
        )

    assert run_count(context) == 0


def test_modified_filename_rejected(context):
    proposal = issue(context)

    with pytest.raises(
        service.ConfirmationRejected,
        match="confirmation_binding_mismatch",
    ):
        consume(
            context,
            proposal,
            filename="different.csv",
        )

    assert run_count(context) == 0


def test_cross_user_rejected(context):
    proposal = issue(context)

    with pytest.raises(
        (service.ConfirmationRejected, SessionNotFound)
    ):
        consume(
            context,
            proposal,
            owner_id=context["outsider"],
        )

    assert run_count(context) == 0


def test_cross_session_rejected(context):
    proposal = issue(context)

    another = create_session(
        context["owner"],
        "Another session",
    )

    with pytest.raises(
        service.ConfirmationRejected,
        match="invalid_confirmation",
    ):
        consume(
            context,
            proposal,
            session_id=another["id"],
        )

    assert run_count(context) == 0


def test_forged_token_rejected(context):
    proposal = issue(context)

    with pytest.raises(
        service.ConfirmationRejected,
        match="invalid_confirmation",
    ):
        consume(
            context,
            proposal,
            token=secrets.token_urlsafe(32),
        )

    assert run_count(context) == 0


def test_expired_token_rejected(context):
    proposal = issue(context)

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE intelligence_confirmations
                SET created_at =
                    clock_timestamp() - INTERVAL '180 seconds',
                    expires_at =
                    clock_timestamp() - INTERVAL '61 seconds'
                WHERE id = %s
            """, (proposal["confirmation_id"],))

    with pytest.raises(
        service.ConfirmationRejected,
        match="confirmation_expired",
    ):
        consume(context, proposal)

    assert run_count(context) == 0


def test_disabled_account_rejected(context):
    proposal = issue(context)

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE users
                SET active = FALSE
                WHERE id = %s
            """, (context["owner"],))

    with pytest.raises(
        service.ConfirmationRejected,
        match="identity_not_authorized",
    ):
        consume(context, proposal)

    assert run_count(context) == 0


def test_role_revocation_rejected(context):
    proposal = issue(context)

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE users
                SET role = 'auditor'
                WHERE id = %s
            """, (context["owner"],))

    with pytest.raises(
        service.ConfirmationRejected,
        match="identity_not_authorized",
    ):
        consume(context, proposal)

    assert run_count(context) == 0


def test_unsupported_workflow_rejected(context):
    with pytest.raises(service.ConfirmationRejected):
        issue(context, intent=Intent.LEDGER)

    assert run_count(context) == 0


def test_concurrent_consumption(context):
    proposal = issue(context)
    barrier = Barrier(8)

    def attempt():
        barrier.wait(timeout=15)

        try:
            consume(context, proposal)
            return "completed"

        except service.ConfirmationRejected as exc:
            assert str(exc) == (
                "confirmation_already_consumed"
            )

            return "rejected"

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(
            pool.map(lambda _: attempt(), range(8))
        )

    assert results.count("completed") == 1
    assert results.count("rejected") == 7
    assert run_count(context) == 1


def test_transaction_rollback(context, monkeypatch):
    proposal = issue(context)

    original = service.audit

    def fail_after_consumption(
        cursor, actor, event, resource, outcome
    ):
        if event == "intelligence_confirmation_consumed":
            raise RuntimeError(
                "Injected transaction failure"
            )

        return original(
            cursor, actor, event, resource, outcome
        )

    monkeypatch.setattr(
        service, "audit", fail_after_consumption
    )

    with pytest.raises(
        RuntimeError,
        match="Injected transaction failure",
    ):
        consume(context, proposal)

    assert run_count(context) == 0

    stored = record(proposal)

    assert stored["consumed_at"] is None
    assert stored["run_id"] is None

    monkeypatch.setattr(
        service, "audit", original
    )

    consume(context, proposal)

    assert run_count(context) == 1
