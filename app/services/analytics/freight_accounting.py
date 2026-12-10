import json

from decimal import Decimal

from psycopg.types.json import Jsonb

from app.core.database import connect
from app.services.analytics.freight_model import (
    MODEL_ID,
    train_model,
    estimate,
)


SHIPMENTS = [
    {
        "shipment_id": "FREIGHT-NOV-001",
        "distance_km": 850,
        "cargo_tonnes": 18,
        "load_utilization": 0.72,
        "transport_mode": "road",
    },
    {
        "shipment_id": "FREIGHT-NOV-002",
        "distance_km": 2200,
        "cargo_tonnes": 24,
        "load_utilization": 0.86,
        "transport_mode": "rail",
    },
    {
        "shipment_id": "FREIGHT-NOV-003",
        "distance_km": 4200,
        "cargo_tonnes": 28,
        "load_utilization": 0.90,
        "transport_mode": "sea",
    },
]


def initialize_estimates():

    model, metrics = train_model()

    predictions = []

    for shipment in SHIPMENTS:

        inputs = {
            key: value
            for key, value in shipment.items()
            if key != "shipment_id"
        }

        predictions.append((
            shipment["shipment_id"],
            inputs,
            estimate(inputs),
        ))

    with connect() as connection:

        period = connection.execute("""
            SELECT status
            FROM reporting_periods
            WHERE id = '2026-11'
            FOR UPDATE
        """).fetchone()

        if period != ("collecting",):
            raise RuntimeError(
                "November period is not accepting records"
            )

        connection.execute("""
            INSERT INTO ml_models
                (id, model_type, metrics)
            VALUES (%s, %s, %s)
            ON CONFLICT (id) DO NOTHING
        """, (
            MODEL_ID,
            "freight_emissions_regression",
            Jsonb(metrics),
        ))

        stored = connection.execute("""
            SELECT metrics FROM ml_models
            WHERE id = %s
        """, (MODEL_ID,)).fetchone()[0]

        if stored != metrics:
            raise RuntimeError(
                "Model version conflict; create a new model ID"
            )

        connection.execute("""
            INSERT INTO emission_factors (
                id, version, activity_type,
                unit, scope, kg_co2e_per_unit,
                source, simulated
            )
            VALUES (
                'FREIGHT-ML-V1',
                'ML-v1',
                'estimated_freight_emissions',
                'kgCO2e',
                3,
                1.0,
                'ML prediction unit conversion; not a physical factor',
                TRUE
            )
            ON CONFLICT (id) DO NOTHING
        """)

        for shipment_id, inputs, prediction in predictions:

            activity_id = "ML-" + shipment_id

            quantity = Decimal(
                str(prediction["estimated_kgco2e"])
            )

            connection.execute("""
                INSERT INTO activity_records (
                    id, period_id, factor_id,
                    meter_id, quantity, source, simulated
                )
                VALUES (
                    %s, '2026-11', 'FREIGHT-ML-V1',
                    %s, %s, 'ml_freight_estimate', TRUE
                )
                ON CONFLICT (id) DO NOTHING
            """, (
                activity_id,
                shipment_id,
                quantity,
            ))

            connection.execute("""
                INSERT INTO freight_estimates (
                    shipment_id, period_id, model_id,
                    activity_record_id, inputs, prediction
                )
                VALUES (
                    %s, '2026-11', %s,
                    %s, %s, %s
                )
                ON CONFLICT (shipment_id) DO NOTHING
            """, (
                shipment_id,
                MODEL_ID,
                activity_id,
                Jsonb(inputs),
                Jsonb(prediction),
            ))

            stored_quantity = connection.execute("""
                SELECT quantity
                FROM activity_records
                WHERE id = %s
            """, (activity_id,)).fetchone()[0]

            stored_prediction = connection.execute("""
                SELECT prediction
                FROM freight_estimates
                WHERE shipment_id = %s
            """, (shipment_id,)).fetchone()[0]

            if (
                stored_quantity != quantity
                or stored_prediction != prediction
            ):
                raise RuntimeError(
                    "Existing shipment estimate differs"
                )

    print("Freight estimates persisted successfully")

    print(json.dumps(metrics, indent=2))

    for shipment_id, _, prediction in predictions:

        print(
            shipment_id,
            "| Estimated:",
            prediction["estimated_kgco2e"],
            "kgCO2e",
        )


if __name__ == "__main__":
    initialize_estimates()
