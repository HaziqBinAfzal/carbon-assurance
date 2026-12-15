import hashlib
import json

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect
from app.core.security import audit


def canonical_bytes(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")


def evidence_digest(value):
    return hashlib.sha256(
        canonical_bytes(value)
    ).hexdigest()


def json_safe(value):
    return json.loads(canonical_bytes(value))


def collect_evidence(period_id, actor_id):

    with connect() as conn:

        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
            )

            cur.execute("""
                SELECT p.id, p.company_id,
                       p.start_date, p.end_date, p.status,
                       c.name AS company_name,
                       c.industry, c.simulated
                FROM reporting_periods p
                JOIN companies c ON c.id = p.company_id
                WHERE p.id = %s
            """, (period_id,))

            period = cur.fetchone()

            if period is None:
                raise ValueError("Reporting period not found")

            cur.execute("""
                SELECT
                    a.id,
                    a.meter_id,
                    a.quantity,
                    a.source,
                    a.simulated,
                    a.created_at,
                    f.id AS factor_id,
                    f.version AS factor_version,
                    f.activity_type,
                    f.unit,
                    f.scope,
                    f.kg_co2e_per_unit,
                    f.source AS factor_source,
                    f.simulated AS factor_simulated,
                    (
                        a.quantity * f.kg_co2e_per_unit / 1000
                    ) AS emissions_tco2e
                FROM activity_records a
                JOIN emission_factors f
                    ON f.id = a.factor_id
                WHERE a.period_id = %s
                ORDER BY a.id
            """, (period_id,))

            activity = cur.fetchall()

            cur.execute("""
                SELECT jurisdiction, entity_category,
                       financial_year_start, average_employees,
                       net_turnover_eur, sec_registrant,
                       evidence_reference, simulated,
                       updated_by, updated_at
                FROM regulatory_profiles
                WHERE period_id = %s
            """, (period_id,))

            regulatory_profile = cur.fetchone()


            cur.execute("""
                SELECT event_id, meter_id,
                       event_timestamp, topic,
                       payload, payload_hash,
                       influx_synced, received_at
                FROM telemetry_events
                WHERE period_id = %s
                ORDER BY event_id
            """, (period_id,))

            telemetry = cur.fetchall()

            cur.execute("""
                SELECT shipment_id, model_id,
                       activity_record_id,
                       inputs, prediction, created_at
                FROM freight_estimates
                WHERE period_id = %s
                ORDER BY shipment_id
            """, (period_id,))

            freight = cur.fetchall()

            cur.execute("""
                SELECT id, category, severity,
                       status, created_at
                FROM findings
                WHERE period_id = %s
                ORDER BY id
            """, (period_id,))

            findings = cur.fetchall()

            cur.execute("""
                SELECT event_id, model_id,
                       result, created_at
                FROM telemetry_assessments
                WHERE period_id = %s
                ORDER BY event_id, model_id
            """, (period_id,))

            assessments = cur.fetchall()

            from decimal import Decimal

            totals = {
                "scope1_tco2e": Decimal("0"),
                "scope2_tco2e": Decimal("0"),
                "scope3_tco2e": Decimal("0"),
            }

            present_scopes = set()

            for record in activity:
                scope = int(record["scope"])

                present_scopes.add(scope)

                totals[f"scope{scope}_tco2e"] += (
                    record["emissions_tco2e"]
                )

            evidence = json_safe({
                "schema_version": "carbon-evidence-v2",
                "period": period,
                "regulatory_profile": regulatory_profile,
                "activity_records": activity,
                "telemetry_events": telemetry,
                "scope3_estimates": freight,
                "findings": findings,
                "telemetry_assessments": assessments,
                "emissions": {
                    **totals,
                    "known_total_tco2e": sum(totals.values()),
                    "missing_scopes": [
                        scope for scope in (1, 2, 3)
                        if scope not in present_scopes
                    ],
                    "credit_deductions_applied": False,
                },
                "limitations": [
                    "Demonstration data may be simulated",
                    "Scope 3 estimates are not complete category coverage",
                    "Cross-period restricted evidence is excluded",
                    "Independent assurance has not been granted",
                ],
            })

            digest = evidence_digest(evidence)

            snapshot_id = "EVD-" + hashlib.sha256(
                f"{period_id}|{digest}".encode()
            ).hexdigest()

            cur.execute("""
                INSERT INTO evidence_snapshots (
                    id, period_id, collected_by,
                    content_sha256, evidence
                )
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (period_id, content_sha256)
                DO NOTHING
            """, (
                snapshot_id,
                period_id,
                actor_id,
                digest,
                Jsonb(evidence),
            ))

            created = cur.rowcount == 1

            if created:
                audit(
                    cur,
                    actor_id,
                    "evidence_snapshot_created",
                    snapshot_id,
                    "success",
                )

            cur.execute("""
                SELECT *
                FROM evidence_snapshots
                WHERE id = %s
            """, (snapshot_id,))

            result = cur.fetchone()

            return {
                "created": created,
                "snapshot": result,
            }


def list_evidence(period_id):

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT id, period_id, collected_by,
                       content_sha256, created_at
                FROM evidence_snapshots
                WHERE period_id = %s
                ORDER BY created_at DESC, id
            """, (period_id,))

            return cur.fetchall()


def get_evidence(period_id, snapshot_id):

    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:

            cur.execute("""
                SELECT *
                FROM evidence_snapshots
                WHERE period_id = %s AND id = %s
            """, (period_id, snapshot_id))

            return cur.fetchone()
