from app.services.analytics.published_benchmarks import published_reference
import hashlib
import json

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect
from app.services.analytics.benchmark_model import (
    intensity,
    compare,
)
from app.services.analytics.benchmark_data import (
    DATASET_VERSION,
    METHODOLOGY,
)


def json_safe(value):

    return json.loads(
        json.dumps(value, default=str)
    )


def assess_period(period_id, persist=False):

    with connect() as connection:

        connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
        )

        with connection.cursor(row_factory=dict_row) as cursor:

            cursor.execute("""
                SELECT p.id, p.company_id, c.industry
                FROM reporting_periods p
                JOIN companies c ON c.id = p.company_id
                WHERE p.id = %s
            """, (period_id,))

            period = cursor.fetchone()

            if period is None:
                raise LookupError("Reporting period not found")

            cursor.execute("""
                SELECT period_id, output_tonnes,
                       source, simulated
                FROM production_records
                WHERE period_id = %s
            """, (period_id,))

            production = cursor.fetchone()

            cursor.execute("""
                SELECT
                    a.id,
                    a.quantity,
                    a.source,
                    a.simulated,
                    f.id AS factor_id,
                    f.version AS factor_version,
                    f.scope,
                    f.kg_co2e_per_unit,
                    a.quantity * f.kg_co2e_per_unit / 1000
                        AS emissions_tco2e
                FROM activity_records a
                JOIN emission_factors f
                    ON f.id = a.factor_id
                WHERE a.period_id = %s
                AND f.scope IN (1, 2)
                ORDER BY a.id
            """, (period_id,))

            records = cursor.fetchall()

            cursor.execute("""
                SELECT *
                FROM industry_peers
                WHERE dataset_version = %s
                AND industry = %s
                AND reporting_period = %s
                AND methodology = %s
                AND simulated = TRUE
                ORDER BY id
            """, (
                DATASET_VERSION,
                period["industry"],
                period_id,
                METHODOLOGY,
            ))

            peers = cursor.fetchall()

            missing = []

            if production is None:
                missing.append("Production output unavailable")

            if {row["scope"] for row in records} != {1, 2}:
                missing.append("Scope 1 or Scope 2 records missing")

            if len(peers) < 5:
                missing.append(
                    "Insufficient same-period comparable peers"
                )

            if missing:

                return {
                    "period_id": period_id,
                    "status": "insufficient_evidence",
                    "reasons": missing,
                    "simulated": True,
                    "assessment": None,
                    "published_reference": published_reference(),
                }

            gross = sum(
                row["emissions_tco2e"]
                for row in records
            )

            company = intensity(
                gross,
                production["output_tonnes"],
            )

            peer_values = [
                intensity(
                    row["scope1_tco2e"] + row["scope2_tco2e"],
                    row["production_tonnes"],
                )
                for row in peers
            ]

            result = compare(company, peer_values)

            evidence = json_safe({
                "period_id": period_id,
                "dataset_version": DATASET_VERSION,
                "methodology": METHODOLOGY,
                "production": production,
                "gross_scope1_scope2_tco2e": gross,
                "accounting_records": records,
                "peer_records": peers,
                "excluded_scope3": True,
            })

            canonical = json.dumps(
                evidence,
                sort_keys=True,
                separators=(",", ":"),
            ).encode()

            fingerprint = hashlib.sha256(
                canonical
            ).hexdigest()

            assessment_id = hashlib.sha256(
                (
                    "benchmark-v1:" + period_id +
                    ":" + fingerprint
                ).encode()
            ).hexdigest()

            finding = None

            if result["severity"] is not None:

                finding = {
                    "category": "above_peer_benchmark",
                    "severity": result["severity"],
                    "evidence_hash": fingerprint,
                    "human_review_required": True,
                    "recommendation": (
                        "Investigate energy efficiency, fuel mix, "
                        "product mix and reporting boundaries. "
                        "Above-benchmark intensity alone does not "
                        "establish noncompliance or greenwashing."
                    ),
                }

            response = {
                "period_id": period_id,
                "assessment_id": assessment_id,
                "status": "assessed",
                "dataset_version": DATASET_VERSION,
                "assessment": result,
                "published_reference": published_reference(),
                "finding": finding,
                "evidence_hash": fingerprint,
                "evidence": evidence,
                "simulated": True,
                "independently_verified": False,
            }

            if persist:

                cursor.execute("""
                    INSERT INTO benchmark_assessments (
                        id, period_id, dataset_version,
                        evidence_hash, result
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                """, (
                    assessment_id,
                    period_id,
                    DATASET_VERSION,
                    fingerprint,
                    Jsonb(response),
                ))

            return response


def assess_all():

    with connect() as connection:

        periods = connection.execute("""
            SELECT period_id
            FROM production_records
            ORDER BY period_id
        """).fetchall()

    return [
        assess_period(row[0], persist=True)
        for row in periods
    ]


if __name__ == "__main__":

    for result in assess_all():

        print(json.dumps({
            "period_id": result["period_id"],
            "status": result["status"],
            "assessment": result["assessment"],
        }, indent=2))
