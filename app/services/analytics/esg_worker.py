import logging

from app.services.analytics.benchmark_service import (
    assess_all as assess_benchmarks,
)
import signal
import threading

from app.services.analytics.esg_service import (
    register_model,
    assess_all,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger("esg-worker")
STOP = threading.Event()


def main():

    signal.signal(
        signal.SIGTERM, lambda *_: STOP.set()
    )

    signal.signal(
        signal.SIGINT, lambda *_: STOP.set()
    )

    register_model()

    logger.info("ESG classification model initialized")

    while not STOP.is_set():

        try:

            created = assess_all()

            if created:
                logger.info(
                    "New ESG assessments: %s", created
                )

        except Exception:

            logger.exception(
                "ESG assessment failed; will retry"
            )

        try:
            assess_benchmarks()
        except Exception:
            logger.exception(
                "Benchmark assessment failed; will retry"
            )

        STOP.wait(30)


if __name__ == "__main__":
    main()
