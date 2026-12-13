"""Unit tests for execution timing."""

from unittest.mock import MagicMock

import pytest

from efdeip.core.timing import (
    calculate_throughput,
    log_execution_time,
    timed,
)

pytestmark = pytest.mark.unit


def test_successful_operation_logging() -> None:
    logger = MagicMock()

    with log_execution_time(
        logger,
        "extract_transactions",
    ):
        pass

    assert logger.info.call_count == 2

    first_call = logger.info.call_args_list[0]
    last_call = logger.info.call_args_list[1]

    assert first_call.args[0] == "operation_started"

    assert last_call.args[0] == ("operation_completed")

    assert last_call.kwargs["status"] == "success"
    assert last_call.kwargs["duration_ms"] >= 0


def test_failed_operation_logging() -> None:
    logger = MagicMock()

    with (
        pytest.raises(ValueError),
        log_execution_time(
            logger,
            "extract_transactions",
        ),
    ):
        raise ValueError("Synthetic failure")

    logger.exception.assert_called_once()

    call = logger.exception.call_args

    assert call.args[0] == "operation_failed"
    assert call.kwargs["status"] == "failed"
    assert call.kwargs["duration_ms"] >= 0


def test_exception_is_not_swallowed() -> None:
    logger = MagicMock()

    with (
        pytest.raises(
            RuntimeError,
            match="Synthetic failure",
        ),
        log_execution_time(
            logger,
            "load_transactions",
        ),
    ):
        raise RuntimeError("Synthetic failure")


def test_duration_calculation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logger = MagicMock()

    times = iter([10.0, 11.25])

    monkeypatch.setattr(
        "efdeip.core.timing.perf_counter",
        lambda: next(times),
    )

    with log_execution_time(
        logger,
        "test_operation",
    ):
        pass

    call = logger.info.call_args

    assert call.kwargs["duration_ms"] == 1250.0


def test_timed_decorator_return_value() -> None:
    logger = MagicMock()

    @timed(logger, "add_numbers")
    def add(
        first: int,
        second: int,
    ) -> int:
        return first + second

    assert add(10, 20) == 30


def test_timed_decorator_keyword_arguments() -> None:
    logger = MagicMock()

    @timed(logger)
    def multiply(
        first: int,
        second: int,
    ) -> int:
        return first * second

    assert (
        multiply(
            first=10,
            second=5,
        )
        == 50
    )


def test_timed_decorator_preserves_metadata() -> None:
    logger = MagicMock()

    @timed(logger)
    def example() -> str:
        """Example documentation."""

        return "success"

    assert example.__name__ == "example"
    assert example.__doc__ == "Example documentation."


def test_timed_decorator_failure() -> None:
    logger = MagicMock()

    @timed(logger)
    def fail() -> None:
        raise ValueError("Synthetic failure")

    with pytest.raises(ValueError):
        fail()

    logger.exception.assert_called_once()


def test_calculate_throughput() -> None:
    assert (
        calculate_throughput(
            10000,
            2000,
        )
        == 5000.0
    )


def test_zero_records_throughput() -> None:
    assert (
        calculate_throughput(
            0,
            1000,
        )
        == 0.0
    )


@pytest.mark.parametrize(
    "duration_ms",
    [0.0, -1.0, -100.0],
)
def test_invalid_duration(
    duration_ms: float,
) -> None:
    with pytest.raises(ValueError):
        calculate_throughput(
            100,
            duration_ms,
        )


def test_negative_record_count() -> None:
    with pytest.raises(ValueError):
        calculate_throughput(
            -100,
            1000,
        )
