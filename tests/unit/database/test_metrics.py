"""Database connection pool monitoring tests."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool, QueuePool

from efdeip.database.metrics import collect_pool_metrics

pytestmark = pytest.mark.unit


@pytest.fixture
def engine() -> Iterator[Engine]:
    database_engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        poolclass=QueuePool,
        pool_size=2,
        max_overflow=1,
    )

    try:
        yield database_engine
    finally:
        database_engine.dispose()


def test_initial_pool_metrics(engine: Engine) -> None:
    metrics = collect_pool_metrics(engine)

    assert metrics.pool_size == 2
    assert metrics.checked_in == 0
    assert metrics.checked_out == 0
    assert metrics.overflow == 0


def test_checked_out_connection(engine: Engine) -> None:
    with engine.connect():
        metrics = collect_pool_metrics(engine)

        assert metrics.checked_out == 1


def test_connection_returned_to_pool(
    engine: Engine,
) -> None:
    with engine.connect():
        pass

    metrics = collect_pool_metrics(engine)

    assert metrics.checked_out == 0
    assert metrics.checked_in == 1


def test_pool_overflow(engine: Engine) -> None:
    with (
        engine.connect(),
        engine.connect(),
        engine.connect(),
    ):
        metrics = collect_pool_metrics(engine)

        assert metrics.checked_out == 3
        assert metrics.overflow == 1


def test_pool_metrics_after_disposal(
    engine: Engine,
) -> None:
    with engine.connect():
        pass

    engine.dispose()

    metrics = collect_pool_metrics(engine)

    assert metrics.checked_out == 0
    assert metrics.checked_in == 0


def test_unsupported_pool() -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        poolclass=NullPool,
    )

    try:
        with pytest.raises(
            TypeError,
            match="QueuePool",
        ):
            collect_pool_metrics(engine)
    finally:
        engine.dispose()
