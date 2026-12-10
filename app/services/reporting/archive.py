import base64

from datetime import datetime, timezone

from cryptography.exceptions import InvalidSignature

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect
from app.core.security import audit

from app.services.audit.evidence import (
    canonical_bytes,
    evidence_digest,
    json_safe,
)

from app.services.audit.signatures import (
    load_private_key,
    key_identifier,
)

from app.services.reporting.disclosure import generate_report


DOMAIN = "CARBON-ASSURANCE-DISCLOSURE-V1"


def signature_message(record):

    return canonical_bytes({
        "domain": DOMAIN,
        "algorithm": "Ed25519",
        "id": record["id"],
        "period_id": record["period_id"],
        "snapshot_id": record["snapshot_id"],
        "report_sha256": record["report_sha256"],
        "key_id": record["key_id"],
        "generated_by": record["generated_by"],
        "created_at": record["created_at"],
    })


def normalize(record):

    result = dict(record)

    if isinstance(result["created_at"], datetime):

        result["created_at"] = (
            result["created_at"]
            .astimezone(timezone.utc)
            .isoformat()
        )

    return json_safe(result)


def verify_report(record, public_key):

    try:

        record = normalize(record)

        if evidence_digest(record["report"]) != (
            record["report_sha256"]
        ):
            return False

        if record["id"] != "RPT-" + record["report_sha256"]:
            return False

        if record["key_id"] != key_identifier(public_key):
            return False

        report = record["report"]

        if report["reporting_period"]["id"] != record["period_id"]:
            return False

        if report["evidence"]["snapshot_id"] != record["snapshot_id"]:
            return False

        public_key.verify(
            base64.b64decode(
                record["signature"],
                validate=True,
            ),
            signature_message(record),
        )

        return True

    except (
        InvalidSignature,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ):
        return False


def get_report(period_id, report_id):

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT *
                FROM disclosure_reports
                WHERE period_id = %s
                  AND id = %s
            """, (period_id, report_id))

            record = cur.fetchone()

    return normalize(record) if record else None


def list_reports(period_id):

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT id, period_id, snapshot_id,
                       report_sha256, key_id,
                       generated_by, created_at
                FROM disclosure_reports
                WHERE period_id = %s
                ORDER BY created_at DESC, id
            """, (period_id,))

            return json_safe(cur.fetchall())


def archive_report(period_id, actor_id, snapshot_id=None):

    generated = generate_report(
        period_id,
        snapshot_id,
    )

    report = generated["report"]

    key = load_private_key()

    record = {
        "id": generated["report_id"],
        "period_id": period_id,
        "snapshot_id": report["evidence"]["snapshot_id"],
        "report_sha256": generated["report_sha256"],
        "report": report,
        "key_id": key_identifier(key.public_key()),
        "generated_by": actor_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    record["signature"] = base64.b64encode(
        key.sign(signature_message(record))
    ).decode("ascii")

    with connect() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                INSERT INTO disclosure_reports (
                    id, period_id, snapshot_id,
                    report_sha256, report, key_id,
                    signature, generated_by, created_at
                )
                VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
                ON CONFLICT (id) DO NOTHING
            """, (
                record["id"],
                record["period_id"],
                record["snapshot_id"],
                record["report_sha256"],
                Jsonb(record["report"]),
                record["key_id"],
                record["signature"],
                record["generated_by"],
                record["created_at"],
            ))

            created = cur.rowcount == 1

            audit(
                cur,
                actor_id,
                "disclosure_report_archived"
                if created else "disclosure_report_reused",
                record["id"],
                "success",
            )

    stored = get_report(period_id, record["id"])

    if not verify_report(stored, key.public_key()):

        raise ValueError(
            "Archived report verification failed"
        )

    return {
        "created": created,
        "record": stored,
        "signature_verified": True,
        "independently_assured": False,
    }
