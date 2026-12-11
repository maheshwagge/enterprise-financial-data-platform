"""Unit tests for structured logging context."""

import asyncio
from collections.abc import Iterator
from uuid import UUID

import pytest

from efdeip.core.logging_context import (
    batch_log_context,
    bind_log_context,
    clear_log_context,
    generate_correlation_id,
    generate_pipeline_run_id,
    get_log_context,
    log_context,
    pipeline_log_context,
    unbind_log_context,
)

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_log_context() -> Iterator[None]:
    clear_log_context()

    yield

    clear_log_context()


def test_correlation_id_is_valid_uuid() -> None:
    value = generate_correlation_id()

    assert UUID(value).version == 4


def test_correlation_ids_are_unique() -> None:
    assert generate_correlation_id() != generate_correlation_id()


def test_pipeline_run_id_is_valid_uuid() -> None:
    assert UUID(generate_pipeline_run_id()).version == 4


def test_bind_context() -> None:
    bind_log_context(correlation_id="corr-001")

    assert get_log_context() == {"correlation_id": "corr-001"}


def test_unbind_context() -> None:
    bind_log_context(
        correlation_id="corr-001",
        batch_id="batch-001",
    )

    unbind_log_context("batch_id")

    assert "batch_id" not in get_log_context()


def test_clear_context() -> None:
    bind_log_context(correlation_id="corr-001")

    clear_log_context()

    assert get_log_context() == {}


def test_temporary_context() -> None:
    with log_context(batch_id="batch-001"):
        assert get_log_context()["batch_id"] == ("batch-001")

    assert "batch_id" not in get_log_context()


def test_nested_context_restores_previous_value() -> None:
    bind_log_context(batch_id="outer")

    with log_context(batch_id="inner"):
        assert get_log_context()["batch_id"] == "inner"

    assert get_log_context()["batch_id"] == "outer"


def test_context_restored_after_exception() -> None:
    with pytest.raises(ValueError), log_context(batch_id="batch-001"):
        raise ValueError("Synthetic failure")

    assert get_log_context() == {}


def test_pipeline_context_generates_identifiers() -> None:
    with pipeline_log_context("transactions") as run_id:
        context = get_log_context()

        assert context["pipeline_name"] == "transactions"
        assert context["pipeline_run_id"] == run_id
        assert context["correlation_id"]

    assert get_log_context() == {}


def test_explicit_pipeline_identifiers() -> None:
    with pipeline_log_context(
        "transactions",
        pipeline_run_id="run-001",
        correlation_id="corr-001",
    ):
        context = get_log_context()

        assert context["pipeline_run_id"] == "run-001"
        assert context["correlation_id"] == "corr-001"


def test_pipeline_inherits_correlation_id() -> None:
    bind_log_context(correlation_id="parent-correlation")

    with pipeline_log_context("transactions"):
        assert get_log_context()["correlation_id"] == ("parent-correlation")


def test_batch_context() -> None:
    with pipeline_log_context("transactions"):
        with batch_log_context("batch-001"):
            context = get_log_context()

            assert context["batch_id"] == "batch-001"
            assert context["pipeline_name"] == "transactions"

        assert "batch_id" not in get_log_context()


def test_async_context_isolation() -> None:
    async def worker(
        run_id: str,
    ) -> str:
        with log_context(pipeline_run_id=run_id):
            await asyncio.sleep(0)

            return str(get_log_context()["pipeline_run_id"])

    async def execute() -> list[str]:
        return await asyncio.gather(
            worker("run-A"),
            worker("run-B"),
        )

    assert asyncio.run(execute()) == [
        "run-A",
        "run-B",
    ]


def test_context_snapshot_is_independent() -> None:
    bind_log_context(batch_id="original")

    snapshot = get_log_context()

    snapshot["batch_id"] = "modified"

    assert get_log_context()["batch_id"] == "original"
