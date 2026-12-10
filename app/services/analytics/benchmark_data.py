from decimal import Decimal
from pathlib import Path
import csv
import random
import sys

from app.core.database import connect


DATASET_VERSION = "manufacturing-peer-demo-v1"

METHODOLOGY = (
    "Monthly gross Scope 1 and Scope 2 emissions "
    "divided by tonnes of manufactured output"
)


def generate_peers():

    rng = random.Random(175)

    records = []

    for i in range(30):

        output = Decimal(rng.randint(1000, 6000))

        intensity = Decimal(
            str(round(rng.uniform(0.12, 0.34), 4))
        )

        gross = output * intensity

        scope1 = (gross * Decimal("0.25")).quantize(
            Decimal("0.0001")
        )

        scope2 = gross - scope1

        records.append({
            "id": f"DEMO-PEER-{i+1:03d}",
            "dataset_version": DATASET_VERSION,
            "industry": "Industrial manufacturing",
            "reporting_period": "2026-11",
            "production_tonnes": output,
            "scope1_tco2e": scope1,
            "scope2_tco2e": scope2,
            "methodology": METHODOLOGY,
            "simulated": True,
        })

    return records


def seed():

    with connect() as connection:

        connection.execute("""
            INSERT INTO production_records
                (period_id, output_tonnes, source, simulated)
            VALUES
                ('2026-10', 2000, 'synthetic_fixture', TRUE),
                ('2026-11', 2000, 'synthetic_fixture', TRUE)
            ON CONFLICT (period_id) DO NOTHING
        """)

        for peer in generate_peers():

            connection.execute("""
                INSERT INTO industry_peers (
                    id, dataset_version, industry,
                    reporting_period, production_tonnes,
                    scope1_tco2e, scope2_tco2e,
                    methodology, simulated
                )
                VALUES (
                    %(id)s, %(dataset_version)s,
                    %(industry)s, %(reporting_period)s,
                    %(production_tonnes)s,
                    %(scope1_tco2e)s, %(scope2_tco2e)s,
                    %(methodology)s, %(simulated)s
                )
                ON CONFLICT (id) DO NOTHING
            """, peer)

    print("30 synthetic peer records initialized")


if __name__ == "__main__":

    if "--csv" in sys.argv:

        records = generate_peers()

        writer = csv.DictWriter(
            sys.stdout,
            fieldnames=list(records[0])
        )

        writer.writeheader()
        writer.writerows(records)

    else:
        seed()
