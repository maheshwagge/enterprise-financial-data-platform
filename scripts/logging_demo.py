"""Demonstrate enterprise structured logging."""

from pathlib import Path
from time import sleep

from efdeip.core.config import load_settings
from efdeip.core.logger import get_service_logger
from efdeip.core.logging_config import (
    configure_logging,
    shutdown_logging,
)
from efdeip.core.logging_context import (
    batch_log_context,
    pipeline_log_context,
)
from efdeip.core.timing import (
    log_execution_time,
    timed,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """Execute a synthetic logging demonstration."""

    settings = load_settings(PROJECT_ROOT / "configs")

    configure_logging(
        settings,
        PROJECT_ROOT,
    )

    logger = get_service_logger(
        "demo",
        settings,
    )

    @timed(logger, "transform_transactions")
    def transform(
        records: list[int],
    ) -> list[int]:
        sleep(0.1)

        return [record * 2 for record in records]

    try:
        logger.info(
            "application_started",
            component="logging_demo",
        )

        with pipeline_log_context(
            pipeline_name="mysql_transactions_batch",
        ) as run_id:
            logger.info(
                "pipeline_started",
                source="mysql",
                destination="bronze",
            )

            with (
                log_execution_time(
                    logger,
                    "transaction_pipeline",
                ),
                batch_log_context("batch-001"),
            ):
                with log_execution_time(
                    logger,
                    "extract_transactions",
                ):
                    sleep(0.2)
                    records = list(range(10000))

                    logger.info(
                        "extraction_completed",
                        records_read=len(records),
                    )

                transformed = transform(records)

                logger.info(
                    "transformation_completed",
                    records_written=len(transformed),
                )

                logger.info(
                    "redaction_demo",
                    password="synthetic-password",
                    customer={
                        "email": "test@example.com",
                        "account_number": "TEST-001",
                    },
                    records_processed=len(records),
                )

                logger.info(
                    "batch_completed",
                    records_written=len(transformed),
                    records_rejected=0,
                )

            logger.info(
                "pipeline_completed",
                completed_run_id=run_id,
                status="success",
            )

        try:
            with log_execution_time(
                logger,
                "simulated_failure",
            ):
                raise ValueError("Synthetic exception message")

        except ValueError:
            logger.warning("expected_demo_failure_handled")

        logger.info("application_completed")

    finally:
        shutdown_logging()


if __name__ == "__main__":
    main()
