import hashlib
import json

from decimal import Decimal

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.database import connect
from app.core.security import audit

from app.services.analytics.esg_service import (
    scope_evidence,
    total,
    json_safe,
)

from app.services.analytics.nlp_engine import (
    extract_claims,
    ENGINE_ID,
)


DEMO_REPORT = (
    "Scope 2 emissions decreased by 20%. "
    "Scope 1 emissions increased by 9.09%. "
    "Scope 3 emissions decreased by 15%. "
    "We are carbon neutral. "
    "We aim to reduce emissions by 30%."
)


def fingerprint(value):

    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        ).encode()
    ).hexdigest()


def evaluate_claim(cursor, claim, period_id, baseline_id):

    result = {
        **claim,
        "independently_verified": False,
        "human_review_required": True,
    }

    if claim["type"] == "future_target":

        result.update({
            "status": "future_target",
            "explanation": "Future commitment, not an achieved reduction.",
        })

        return result

    if claim["type"] != "quantitative_emissions_change":

        result.update({
            "status": "requires_substantiation",
            "explanation": "Additional evidence or manual interpretation required.",
        })

        return result

    current = scope_evidence(
        cursor, period_id, claim["scope"]
    )

    baseline = scope_evidence(
        cursor, baseline_id, claim["scope"]
    )

    current_total = total(current)
    baseline_total = total(baseline)

    result["evidence"] = json_safe({
        "current_period_id": period_id,
        "baseline_period_id": baseline_id,
        "current_records": current,
        "baseline_records": baseline,
        "current_tco2e": current_total,
        "baseline_tco2e": baseline_total,
        "simulated": True,
    })

    if not current or not baseline or baseline_total <= 0:

        result.update({
            "status": "insufficient_evidence",
            "explanation": "Comparable records or positive baseline unavailable.",
        })

        return result

    actual = (
        (current_total - baseline_total)
        / baseline_total * Decimal("100")
    )

    claimed = Decimal(str(claim["claimed_change_pct"]))
    gap = abs(actual - claimed)

    result["actual_change_pct"] = round(float(actual), 4)
    result["discrepancy_pp"] = round(float(gap), 4)

    if gap > Decimal("0.1"):

        result.update({
            "status": "contradicted",
            "severity": "high" if gap >= 20 else "medium",
            "explanation": "Claim contradicts available accounting calculations.",
        })

    else:

        result.update({
            "status": "numerically_consistent",
            "explanation": "Numerically consistent; independent assurance still required.",
        })

    return result


def analyze_report(period_id, baseline_id, title, text, actor):

    claims = extract_claims(text)

    content_hash = hashlib.sha256(text.encode()).hexdigest()

    report_id = fingerprint({
        "period": period_id,
        "baseline": baseline_id,
        "title": title,
        "content_hash": content_hash,
    })

    with connect() as connection:

        connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
        )

        with connection.cursor(row_factory=dict_row) as cursor:

            cursor.execute("""
                SELECT id, company_id, start_date
                FROM reporting_periods
                WHERE id = ANY(%s)
            """, ([period_id, baseline_id],))

            periods = {
                row["id"]: row
                for row in cursor.fetchall()
            }

            if period_id not in periods or baseline_id not in periods:
                raise LookupError("Reporting period not found")

            if (
                periods[period_id]["company_id"]
                != periods[baseline_id]["company_id"]
            ):
                raise ValueError("Incompatible company baseline")

            if (
                periods[baseline_id]["start_date"]
                >= periods[period_id]["start_date"]
            ):
                raise ValueError("Baseline must precede current period")

            results = [
                evaluate_claim(
                    cursor, claim, period_id, baseline_id
                )
                for claim in claims
            ]

            evidence_hash = fingerprint({
                "report": report_id,
                "results": results,
            })

            assessment_id = fingerprint({
                "report": report_id,
                "engine": ENGINE_ID,
                "evidence": evidence_hash,
            })

            result = {
                "assessment_id": assessment_id,
                "report_id": report_id,
                "engine_id": ENGINE_ID,
                "period_id": period_id,
                "baseline_period_id": baseline_id,
                "title": title,
                "report_sha256": content_hash,
                "evidence_sha256": evidence_hash,
                "claims": results,
                "claim_count": len(results),
                "contradictions": sum(
                    r["status"] == "contradicted"
                    for r in results
                ),
                "simulated_evidence": True,
                "independently_verified": False,
            }

            cursor.execute("""
                INSERT INTO sustainability_reports (
                    id, period_id, baseline_period_id,
                    title, report_text,
                    content_sha256, submitted_by
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (id) DO NOTHING
            """, (
                report_id, period_id, baseline_id,
                title, text, content_hash, actor,
            ))

            cursor.execute("""
                INSERT INTO nlp_assessments (
                    id, report_id, engine_id,
                    evidence_hash, result
                )
                VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT (id) DO NOTHING
                RETURNING id
            """, (
                assessment_id,
                report_id,
                ENGINE_ID,
                evidence_hash,
                Jsonb(result),
            ))

            if cursor.fetchone():

                audit(
                    cursor,
                    actor,
                    "nlp_report_assessment",
                    report_id,
                    "success",
                )

            return result


if __name__ == "__main__":

    result = analyze_report(
        "2026-11",
        "2026-10",
        "November sustainability statement",
        DEMO_REPORT,
        "SYSTEM-DEMO",
    )

    for claim in result["claims"]:
        print(
            claim["status"],
            "|",
            claim["sentence"]
        )
