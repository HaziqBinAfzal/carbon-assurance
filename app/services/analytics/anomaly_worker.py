import logging
import signal
import threading

from app.services.analytics.anomaly_service import (
    register_models,
    assess_batch,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("anomaly-worker")

STOP = threading.Event()


def main():

    signal.signal(
        signal.SIGTERM,
        lambda *_: STOP.set()
    )

    signal.signal(
        signal.SIGINT,
        lambda *_: STOP.set()
    )

    register_models()

    logger.info("Anomaly models initialized")

    while not STOP.is_set():

        try:

            assessed = assess_batch()

            if assessed:
                logger.info(
                    "Telemetry assessments completed: %s",
                    assessed,
                )

        except Exception:

            logger.exception(
                "Assessment failed; retrying persistent records"
            )

        STOP.wait(5)


if __name__ == "__main__":
    main()
