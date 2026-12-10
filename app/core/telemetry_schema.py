from app.core.database import connect


def initialize():
    with connect() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS telemetry_events (
                event_id TEXT PRIMARY KEY,
                meter_id TEXT NOT NULL,
                period_id TEXT NOT NULL
                    REFERENCES reporting_periods(id),
                event_timestamp TIMESTAMPTZ NOT NULL,
                topic TEXT NOT NULL,
                payload JSONB NOT NULL,
                payload_hash TEXT NOT NULL,
                influx_synced BOOLEAN NOT NULL DEFAULT FALSE,
                received_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS telemetry_rejections (
                id BIGSERIAL PRIMARY KEY,
                topic TEXT NOT NULL,
                reason TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                received_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS telemetry_pending_idx
            ON telemetry_events(received_at)
            WHERE influx_synced = FALSE
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS telemetry_period_idx
            ON telemetry_events(period_id, event_timestamp)
        """)

    print("Telemetry schema initialized")


if __name__ == "__main__":
    initialize()
