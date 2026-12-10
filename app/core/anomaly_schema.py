from app.core.database import connect


def initialize():

    with connect() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS telemetry_assessments (
                event_id TEXT NOT NULL
                    REFERENCES telemetry_events(event_id),
                model_id TEXT NOT NULL,
                period_id TEXT NOT NULL
                    REFERENCES reporting_periods(id),
                result JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL
                    DEFAULT NOW(),
                PRIMARY KEY (event_id, model_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS telemetry_alerts (
                id TEXT PRIMARY KEY,
                period_id TEXT NOT NULL
                    REFERENCES reporting_periods(id),
                event_id TEXT NOT NULL
                    REFERENCES telemetry_events(event_id),
                category TEXT NOT NULL,
                severity TEXT NOT NULL
                    CHECK (severity IN ('medium', 'high')),
                evidence JSONB NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TIMESTAMPTZ NOT NULL
                    DEFAULT NOW()
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS telemetry_alert_period_idx
            ON telemetry_alerts(period_id, created_at DESC)
        """)

    print("Anomaly schema initialized")


if __name__ == "__main__":
    initialize()
