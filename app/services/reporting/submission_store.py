"""Transactional simulated regulatory submissions."""

from uuid import uuid4
from datetime import datetime, timezone

from psycopg.rows import dict_row

from app.core.database import connect
from app.core.security import audit
from app.services.audit.evidence import evidence_digest, json_safe
from app.services.audit.trust import verification_public_key
from app.services.reporting.archive import verify_report
from app.services.reporting.submission import transition


DESTINATIONS = {"SEC", "EU-CSRD"}


def append_event(cur, submission_id, previous, status,
                 action, actor, role):

    cur.execute("""
        SELECT event_sha256
        FROM regulatory_submission_events
        WHERE submission_id = %s
        ORDER BY id DESC LIMIT 1
    """, (submission_id,))

    last = cur.fetchone()
    previous_hash = last["event_sha256"] if last else None
    timestamp = datetime.now(timezone.utc)

    event = {
        "submission_id": submission_id,
        "previous_status": previous,
        "new_status": status,
        "action": action,
        "actor_id": actor,
        "actor_role": role,
        "previous_event_sha256": previous_hash,
        "created_at": timestamp.isoformat(),
    }

    cur.execute("""
        INSERT INTO regulatory_submission_events (
            submission_id, previous_status, new_status,
            action, actor_id, actor_role,
            event_sha256, previous_event_sha256, created_at
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        submission_id, previous, status, action,
        actor, role, evidence_digest(event),
        previous_hash, timestamp,
    ))

    audit(cur, actor, "regulatory_" + action,
          submission_id, "success")


def prepare(period_id, report_id, destination, actor, role):

    if role != "sustainability":
        raise PermissionError("Preparation not authorized")

    if destination not in DESTINATIONS:
        raise ValueError("Unsupported destination")

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT * FROM disclosure_reports
                WHERE id = %s AND period_id = %s
                FOR SHARE
            """, (report_id, period_id))

            report = cur.fetchone()

            if not report:
                raise LookupError("Report not found")

            if not verify_report(report, verification_public_key()):
                raise ValueError("Report integrity failed")

            submission_id = "SUB-" + uuid4().hex

            cur.execute("""
                INSERT INTO regulatory_submissions (
                    id, report_id, period_id, report_sha256,
                    destination, status, prepared_by
                ) VALUES (%s,%s,%s,%s,%s,'PREPARED',%s)
                ON CONFLICT (report_id, destination) DO NOTHING
                RETURNING *
            """, (
                submission_id, report_id, period_id,
                report["report_sha256"], destination, actor,
            ))

            record = cur.fetchone()

            if not record:
                raise ValueError("Submission already exists")

            append_event(
                cur, submission_id, None, "PREPARED",
                "prepare", actor, role,
            )

            return json_safe(record)


def advance(period_id, submission_id, action, actor, role):

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT * FROM regulatory_submissions
                WHERE id = %s AND period_id = %s
                FOR UPDATE
            """, (submission_id, period_id))

            record = cur.fetchone()

            if not record:
                raise LookupError("Submission not found")

            result = transition(
                record["status"], action, role,
                actor, record["prepared_by"],
            )

            cur.execute("""
                SELECT * FROM disclosure_reports
                WHERE id = %s AND period_id = %s
                FOR SHARE
            """, (record["report_id"], period_id))

            report = cur.fetchone()

            if (
                not report
                or report["report_sha256"] != record["report_sha256"]
                or not verify_report(
                    report, verification_public_key()
                )
            ):
                raise ValueError("Report integrity failed")

            approver = record["approved_by"]
            receipt = record["receipt_id"]

            if action == "approve":
                approver = actor

            if action == "simulate_submit":
                receipt = "SIM-RECEIPT-" + uuid4().hex

            cur.execute("""
                UPDATE regulatory_submissions
                SET status = %s, approved_by = %s,
                    receipt_id = %s, updated_at = NOW()
                WHERE id = %s
                RETURNING *
            """, (
                result["status"], approver,
                receipt, submission_id,
            ))

            updated = cur.fetchone()

            append_event(
                cur, submission_id, record["status"],
                result["status"], action, actor, role,
            )

            return json_safe(updated)


def history(period_id, submission_id):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT * FROM regulatory_submissions
                WHERE id = %s AND period_id = %s
                FOR SHARE
            """, (submission_id, period_id))

            record = cur.fetchone()

            if not record:
                raise LookupError("Submission not found")

            cur.execute("""
                SELECT * FROM regulatory_submission_events
                WHERE submission_id = %s
                ORDER BY id
            """, (submission_id,))

            events = cur.fetchall()

            previous_hash = None
            previous_status = None
            valid = bool(events)

            for index, event in enumerate(events):
                payload = {
                    "submission_id": submission_id,
                    "previous_status": event["previous_status"],
                    "new_status": event["new_status"],
                    "action": event["action"],
                    "actor_id": event["actor_id"],
                    "actor_role": event["actor_role"],
                    "previous_event_sha256":
                        event["previous_event_sha256"],
                    "created_at": event["created_at"]
                        .astimezone(timezone.utc).isoformat(),
                }

                if (
                    event["previous_event_sha256"] != previous_hash
                    or event["previous_status"] != previous_status
                    or evidence_digest(payload) != event["event_sha256"]
                ):
                    valid = False

                if index == 0:
                    if (
                        event["action"] != "prepare"
                        or event["new_status"] != "PREPARED"
                        or event["actor_role"] != "sustainability"
                        or event["actor_id"] != record["prepared_by"]
                    ):
                        valid = False
                else:
                    try:
                        expected = transition(
                            previous_status,
                            event["action"],
                            event["actor_role"],
                            event["actor_id"],
                            record["prepared_by"],
                        )
                        if expected["status"] != event["new_status"]:
                            valid = False
                    except (ValueError, PermissionError):
                        valid = False

                previous_hash = event["event_sha256"]
                previous_status = event["new_status"]

            valid = valid and previous_status == record["status"]

            return {
                "submission": json_safe(record),
                "events": json_safe(events),
                "event_count": len(events),
                "audit_chain_valid": valid,
                "simulated": True,
                "external_submission": False,
                "regulatory_acceptance": False,
            }
