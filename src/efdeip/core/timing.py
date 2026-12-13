"""Execution timing utilities."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import wraps
from time import perf_counter
from typing import ParamSpec, TypeVar

from structlog.stdlib import BoundLogger

P = ParamSpec("P")
R = TypeVar("R")


@contextmanager
def log_execution_time(
    logger: BoundLogger,
    operation: str,
) -> Iterator[None]:
    """Log operation lifecycle and execution duration."""

    start_time = perf_counter()

    logger.info(
        "operation_started",
        operation=operation,
        status="running",
    )

    try:
        yield

    except Exception:
        duration_ms = round(
            (perf_counter() - start_time) * 1000,
            3,
        )

        logger.exception(
            "operation_failed",
            operation=operation,
            duration_ms=duration_ms,
            status="failed",
        )

        raise

    else:
        duration_ms = round(
            (perf_counter() - start_time) * 1000,
            3,
        )

        logger.info(
            "operation_completed",
            operation=operation,
            duration_ms=duration_ms,
            status="success",
        )


def timed(
    logger: BoundLogger,
    operation: str | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Decorate synchronous functions with execution timing."""

    def decorator(
        function: Callable[P, R],
    ) -> Callable[P, R]:

        operation_name = operation or function.__qualname__

        @wraps(function)
        def wrapper(
            *args: P.args,
            **kwargs: P.kwargs,
        ) -> R:
            with log_execution_time(
                logger,
                operation_name,
            ):
                return function(*args, **kwargs)

        return wrapper

    return decorator


def calculate_throughput(
    records: int,
    duration_ms: float,
) -> float:
    """Calculate processed records per second."""

    if records < 0:
        raise ValueError("Record count cannot be negative.")

    if duration_ms <= 0:
        raise ValueError("Duration must be greater than zero.")

    return round(
        records / (duration_ms / 1000),
        3,
    )
