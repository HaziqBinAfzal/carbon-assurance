from app.core.database import connect


def initialize():

    with connect() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS ml_models (
                id TEXT PRIMARY KEY,
                model_type TEXT NOT NULL,
                metrics JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL
                    DEFAULT NOW()
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS freight_estimates (
                shipment_id TEXT PRIMARY KEY,
                period_id TEXT NOT NULL
                    REFERENCES reporting_periods(id),
                model_id TEXT NOT NULL
                    REFERENCES ml_models(id),
                activity_record_id TEXT UNIQUE NOT NULL
                    REFERENCES activity_records(id),
                inputs JSONB NOT NULL,
                prediction JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL
                    DEFAULT NOW()
            )
        """)

    print("ML registry schema initialized")


if __name__ == "__main__":
    initialize()
