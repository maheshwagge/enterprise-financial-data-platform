"""Controlled retry for safe database operations."""

from collections.abc import Callable

from sqlalchemy.exc import DBAPIError
from tenacity import (
    RetryError,
    Retrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from efdeip.database.exceptions import DatabaseRetryExhaustedError

TRANSIENT_MYSQL_ERRORS = frozenset(
    {
        1205,
        1213,
        2002,
        2003,
        2006,
        2013,
    }
)


def is_transient_database_error(
    exception: BaseException,
) -> bool:
    """Identify transient database errors."""

    current: BaseException | None = exception

    while current is not None:
        if isinstance(current, DBAPIError):
            if current.connection_invalidated:
                return True

            arguments = getattr(current.orig, "args", ())

            if arguments and isinstance(arguments[0], int):
                return arguments[0] in TRANSIENT_MYSQL_ERRORS

        current = current.__cause__

    return False


def execute_with_retry[T](
    operation: Callable[[], T],
    *,
    max_attempts: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 10.0,
) -> T:
    """Retry an explicitly safe or idempotent operation."""

    if max_attempts < 1:
        raise ValueError("max_attempts must be positive.")

    if initial_delay <= 0 or max_delay < initial_delay:
        raise ValueError("Invalid retry delays.")

    retrying = Retrying(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential_jitter(
            multiplier=initial_delay,
            max=max_delay,
            jitter=1,
        ),
        retry=retry_if_exception(is_transient_database_error),
        reraise=False,
    )

    try:
        return retrying(operation)

    except RetryError as exc:
        raise DatabaseRetryExhaustedError("Database retry attempts exhausted.") from exc
