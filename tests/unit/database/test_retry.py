"""Database retry policy tests."""

import pytest
from sqlalchemy.exc import OperationalError

from efdeip.database.exceptions import (
    DatabaseConnectionError,
    DatabaseRetryExhaustedError,
)
from efdeip.database.retry import (
    execute_with_retry,
    is_transient_database_error,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "error_code",
    [1205, 1213, 2002, 2003, 2006, 2013],
)
def test_transient_errors(
    error_code: int,
) -> None:
    error = OperationalError(
        None,
        None,
        Exception(error_code, "Transient failure"),
    )

    assert is_transient_database_error(error)


@pytest.mark.parametrize(
    "error_code",
    [1045, 1049, 1062, 1064],
)
def test_permanent_errors(
    error_code: int,
) -> None:
    error = OperationalError(
        None,
        None,
        Exception(error_code, "Permanent failure"),
    )

    assert not is_transient_database_error(error)


def test_retry_recovery() -> None:
    attempts = 0

    def operation() -> str:
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            raise OperationalError(
                None,
                None,
                Exception(2006, "Connection lost"),
            )

        return "SUCCESS"

    result = execute_with_retry(
        operation,
        initial_delay=0.001,
        max_delay=0.001,
    )

    assert result == "SUCCESS"
    assert attempts == 2


def test_retry_exhaustion() -> None:
    attempts = 0

    def operation() -> None:
        nonlocal attempts
        attempts += 1

        raise OperationalError(
            None,
            None,
            Exception(2003, "Connection unavailable"),
        )

    with pytest.raises(DatabaseRetryExhaustedError):
        execute_with_retry(
            operation,
            max_attempts=3,
            initial_delay=0.001,
            max_delay=0.001,
        )

    assert attempts == 3


def test_non_database_exception() -> None:
    assert not is_transient_database_error(ValueError("Invalid input"))


def test_wrapped_transient_exception() -> None:
    original = OperationalError(
        None,
        None,
        Exception(2006, "Connection lost"),
    )

    wrapped = DatabaseConnectionError("Database connection failed")

    wrapped.__cause__ = original

    assert is_transient_database_error(wrapped)


def test_invalidated_connection() -> None:
    error = OperationalError(
        None,
        None,
        Exception("Connection invalidated"),
        connection_invalidated=True,
    )

    assert is_transient_database_error(error)


def test_missing_error_code() -> None:
    error = OperationalError(
        None,
        None,
        Exception(),
    )

    assert not is_transient_database_error(error)


def test_non_numeric_error_code() -> None:
    error = OperationalError(
        None,
        None,
        Exception("Unknown failure"),
    )

    assert not is_transient_database_error(error)


@pytest.mark.parametrize("max_attempts", [0, -1])
def test_invalid_retry_attempts(
    max_attempts: int,
) -> None:
    with pytest.raises(
        ValueError,
        match="max_attempts",
    ):
        execute_with_retry(
            lambda: "SUCCESS",
            max_attempts=max_attempts,
        )


@pytest.mark.parametrize(
    ("initial_delay", "max_delay"),
    [
        (0.0, 10.0),
        (-1.0, 10.0),
        (10.0, 1.0),
    ],
)
def test_invalid_retry_delays(
    initial_delay: float,
    max_delay: float,
) -> None:
    with pytest.raises(
        ValueError,
        match="retry delays",
    ):
        execute_with_retry(
            lambda: "SUCCESS",
            initial_delay=initial_delay,
            max_delay=max_delay,
        )


def test_retry_immediate_success() -> None:
    result = execute_with_retry(lambda: "SUCCESS")

    assert result == "SUCCESS"
