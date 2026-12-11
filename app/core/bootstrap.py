"""Explicit database initialization for VERIDIAN."""

import argparse
import importlib
import logging

from app.core.database import connect

logger = logging.getLogger("veridian.bootstrap")

SCHEMA_MODULES = (
    "schema",
    "identity_schema",
    "telemetry_schema",
    "ml_schema",
    "anomaly_schema",
    "esg_schema",
    "benchmark_schema",
    "nlp_schema",
    "evidence_schema",
    "findings_schema",
    "review_schema",
    "signature_schema",
    "blockchain_schema",
    "compliance_schema",
    "reporting_schema",
    "intelligence_schema",
    "confirmation_schema",
)


def initialize_schemas():
    for name in SCHEMA_MODULES:
        module = importlib.import_module(f"app.core.{name}")
        module.initialize()
        logger.info("Initialized schema: %s", name)


def initialize_demo():
    from app.core.seed import seed

    seed()
    logger.info("Demonstration accounting data initialized")


def initialize_intelligence():
    from app.services.analytics.freight_accounting import (
        initialize_estimates,
    )
    from app.services.analytics.anomaly_service import (
        register_models,
    )
    from app.services.analytics.esg_service import (
        register_model,
        assess_all as assess_esg,
    )
    from app.services.analytics.benchmark_data import seed
    from app.services.analytics.benchmark_service import (
        assess_all as assess_benchmarks,
    )

    initialize_estimates()
    register_models()
    register_model()
    assess_esg()
    seed()
    assess_benchmarks()

    logger.info("Demonstration intelligence initialized")


def verify_database(expected_database):
    with connect() as conn:
        database = conn.execute(
            "SELECT current_database()"
        ).fetchone()[0]

        if database != expected_database:
            raise RuntimeError(
                "Database does not match the explicitly "
                "authorized initialization target"
            )

    logger.info("Database target verified: %s", database)


def verify_schema_inventory():
    with connect() as conn:
        tables = conn.execute("""
            SELECT tablename
            FROM pg_tables
            WHERE schemaname = 'public'
            ORDER BY tablename
        """).fetchall()

    logger.info("Database tables present: %s", len(tables))

    return [row[0] for row in tables]


def main():
    parser = argparse.ArgumentParser(
        description="VERIDIAN database bootstrap"
    )

    parser.add_argument(
        "--database",
        required=True,
        help="Explicitly authorized target database",
    )

    parser.add_argument(
        "--demo",
        action="store_true",
        help="Initialize simulated demonstration data",
    )

    parser.add_argument(
        "--intelligence",
        action="store_true",
        help="Initialize demonstration ML and benchmark data",
    )

    args = parser.parse_args()

    if args.intelligence and not args.demo:
        parser.error("--intelligence requires --demo")

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )

    verify_database(args.database)

    initialize_schemas()

    if args.demo:
        initialize_demo()

    if args.intelligence:
        initialize_intelligence()

    verify_schema_inventory()

    logger.info("VERIDIAN bootstrap completed")


if __name__ == "__main__":
    main()
