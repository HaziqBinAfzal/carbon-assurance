from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from psycopg.rows import dict_row

from app.core.database import connect
from app.core.security import audit


class RegulatoryProfile(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    jurisdiction: str = Field(min_length=2, max_length=100)

    entity_category: Literal[
        "EU_UNDERTAKING", "NON_EU", "UNKNOWN"
    ]

    financial_year_start: int = Field(
        strict=True, ge=1900, le=2100
    )

    average_employees: int | None = Field(
        default=None, strict=True, ge=0, le=2147483647
    )

    net_turnover_eur: Decimal | None = Field(
        default=None, ge=0, max_digits=24, decimal_places=2,
        allow_inf_nan=False,
    )

    sec_registrant: bool | None = Field(
        default=None, strict=True
    )

    evidence_reference: str = Field(
        min_length=1, max_length=1000
    )


def get_profile(period_id):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT * FROM regulatory_profiles
                WHERE period_id = %s
            """, (period_id,))

            return cur.fetchone()


def save_profile(period_id, profile, actor_id):
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""
                SELECT p.id, p.status, c.simulated
                FROM reporting_periods p
                JOIN companies c ON c.id = p.company_id
                WHERE p.id = %s
                FOR UPDATE OF p
            """, (period_id,))

            period = cur.fetchone()

            if period is None:
                raise LookupError("Reporting period not found")

            if period["status"] != "collecting":
                raise ValueError(
                    "Profile changes require a collecting period"
                )

            cur.execute("""
                INSERT INTO regulatory_profiles (
                    period_id, jurisdiction, entity_category,
                    financial_year_start, average_employees,
                    net_turnover_eur, sec_registrant,
                    evidence_reference, simulated, updated_by
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (period_id) DO UPDATE SET
                    jurisdiction = EXCLUDED.jurisdiction,
                    entity_category = EXCLUDED.entity_category,
                    financial_year_start = EXCLUDED.financial_year_start,
                    average_employees = EXCLUDED.average_employees,
                    net_turnover_eur = EXCLUDED.net_turnover_eur,
                    sec_registrant = EXCLUDED.sec_registrant,
                    evidence_reference = EXCLUDED.evidence_reference,
                    simulated = EXCLUDED.simulated,
                    updated_by = EXCLUDED.updated_by,
                    updated_at = NOW()
                RETURNING *
            """, (
                period_id,
                profile.jurisdiction,
                profile.entity_category,
                profile.financial_year_start,
                profile.average_employees,
                profile.net_turnover_eur,
                profile.sec_registrant,
                profile.evidence_reference,
                period["simulated"],
                actor_id,
            ))

            result = cur.fetchone()

            audit(
                cur, actor_id,
                "regulatory_profile_updated",
                period_id, "success",
            )

            return result
