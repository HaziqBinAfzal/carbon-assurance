"""Bounded retry of worker sessions after transient database outages."""
import logging
import time



def run_resilient(session, transient_error, *, sleep=time.sleep, max_delay=30):
    """Re-enter the existing recovery routine, never replay a transaction here."""
    delay = 1
    while True:
        try:
            return session()
        except transient_error:
            logging.getLogger(__name__).warning(
                "Database connection interrupted; retrying worker session in %ss", delay
            )
            sleep(delay)
            delay = min(max_delay, delay * 2)
