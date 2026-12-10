import hashlib
import json

from decimal import Decimal

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect
from app.services.emissions.calculator import (
    inventory,
    percentage_change,
)


def analyze_period(period_id):
    with connect() as connection:
        connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
        )

        with connection.cursor(row_factory=dict_row) as cursor:
            current = inventory(period_id, cursor)

            cursor.execute("""
                SELECT * FROM esg_claims
                WHERE period_id = %s
                ORDER BY id
            """, (period_id,))

            claims = cursor.fetchall()
            results = []

            for claim in claims:
                baseline = inventory(
                    claim["baseline_period_id"], cursor
                )

                scope = claim["scope"]
                key = f"scope{scope}_tco2e"

                previous_value = baseline[key]
                current_value = current[key]
                claimed = claim["claimed_change_pct"]

                comparable = (
                    baseline["period"]["company_id"]
                    == current["period"]["company_id"]
                    and previous_value is not None
                    and previous_value > 0
                    and current_value is not None
                )

                actual = None
                gap = None

                if comparable:
                    actual = percentage_change(
                        previous_value, current_value
                    )
                    gap = abs(actual - claimed)

                discrepancy = (
                    gap is not None
                    and gap > Decimal("0.1")
                )

                details = {
                    "claim_text": claim["claim_text"],
                    "scope": scope,
                    "baseline_period_id":
                        claim["baseline_period_id"],
                    "baseline_tco2e": previous_value,
                    "current_tco2e": current_value,
                    "claimed_change_pct": claimed,
                    "actual_change_pct": actual,
                    "discrepancy_pp": gap,
                    "baseline_evidence": [
                        r for r in baseline["calculations"]
                        if r["scope"] == scope
                    ],
                    "current_evidence": [
                        r for r in current["calculations"]
                        if r["scope"] == scope
                    ],
                    "method": "deterministic_comparison_v1",
                    "human_review_required":
                        discrepancy or not comparable,
                }

                details = json.loads(
                    json.dumps(details, default=str)
                )

                if not comparable:
                    category = "insufficient_evidence"
                    title = "Claim requires additional evidence"
                    severity = "medium"

                elif discrepancy:
                    category = "claim_discrepancy"
                    title = (
                        f"Scope {scope} claim contradicts "
                        "calculated emissions"
                    )
                    severity = (
                        "high" if gap >= 20 else "medium"
                    )

                else:
                    results.append({
                        "claim_id": claim["id"],
                        "result": "numerical_match",
                        "details": details,
                    })
                    continue

                fingerprint = hashlib.sha256(
                    json.dumps(
                        details, sort_keys=True
                    ).encode()
                ).hexdigest()

                finding_id = (
                    f"{claim['id']}-{fingerprint[:32]}"
                )

                cursor.execute("""
                    INSERT INTO findings
                        (id, period_id, claim_id,
                         category, severity, title, details)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                """, (
                    finding_id,
                    period_id,
                    claim["id"],
                    category,
                    severity,
                    title,
                    Jsonb(details),
                ))

                results.append({
                    "claim_id": claim["id"],
                    "finding_id": finding_id,
                    "result": category,
                    "details": details,
                })

            return results
