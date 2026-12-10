from app.core.database import connect


def seed():
    with connect() as connection:
        with connection.cursor() as cursor:

            cursor.execute("""
                INSERT INTO companies
                    (id, name, industry)
                VALUES
                    ('APEX', 'Apex Manufacturing Ltd.',
                     'Industrial manufacturing')
                ON CONFLICT (id) DO NOTHING
            """)

            cursor.execute("""
                INSERT INTO reporting_periods
                    (id, company_id, start_date, end_date)
                VALUES
                    ('2026-10', 'APEX',
                     '2026-10-01', '2026-10-31'),
                    ('2026-11', 'APEX',
                     '2026-11-01', '2026-11-30')
                ON CONFLICT (id) DO NOTHING
            """)

            cursor.execute("""
                INSERT INTO emission_factors
                    (id, version, activity_type, unit,
                     scope, kg_co2e_per_unit, source)
                VALUES
                    ('ELEC-DEMO-V1', 'DEMO-v1',
                     'electricity', 'kWh', 2, 0.4,
                     'Illustrative simulated grid factor'),
                    ('GAS-DEMO-V1', 'DEMO-v1',
                     'natural_gas', 'kWh', 1, 0.2,
                     'Illustrative simulated fuel factor')
                ON CONFLICT (id) DO NOTHING
            """)

            cursor.execute("""
                INSERT INTO activity_records
                    (id, period_id, factor_id,
                     meter_id, quantity, source)
                VALUES
                    ('ELEC-OCT', '2026-10', 'ELEC-DEMO-V1',
                     'ELECTRICITY-001', 1000000, 'seed_fixture'),
                    ('ELEC-NOV', '2026-11', 'ELEC-DEMO-V1',
                     'ELECTRICITY-001', 1250000, 'seed_fixture'),
                    ('GAS-OCT', '2026-10', 'GAS-DEMO-V1',
                     'FUEL-001', 550000, 'seed_fixture'),
                    ('GAS-NOV', '2026-11', 'GAS-DEMO-V1',
                     'FUEL-001', 600000, 'seed_fixture')
                ON CONFLICT (id) DO NOTHING
            """)

            cursor.execute("""
                INSERT INTO esg_claims
                    (id, period_id, baseline_period_id,
                     claim_text, scope, claimed_change_pct)
                VALUES
                    ('CLAIM-001', '2026-11', '2026-10',
                     'Our company achieved a 20% reduction in
                      Scope 2 emissions compared with the
                      previous reporting period.',
                     2, -20)
                ON CONFLICT (id) DO NOTHING
            """)

    print("Simulated manufacturing dataset initialized")


if __name__ == "__main__":
    seed()
