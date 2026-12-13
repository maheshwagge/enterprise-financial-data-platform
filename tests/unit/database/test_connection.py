"""Database connection lifecycle tests."""

from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from efdeip.database.connection import ConnectionManager
from efdeip.database.exceptions import DatabaseConnectionError

pytestmark = pytest.mark.unit


@pytest.fixture
def engine() -> Iterator[Engine]:
    database_engine = create_engine("sqlite+pysqlite:///:memory:")

    try:
        yield database_engine
    finally:
        database_engine.dispose()


def test_connection_acquisition(engine: Engine) -> None:
    manager = ConnectionManager(engine)

    with manager.connection() as connection:
        result = connection.execute(text("SELECT 1")).scalar_one()

        assert result == 1
        assert not connection.closed


def test_connection_closed_after_context(
    engine: Engine,
) -> None:
    manager = ConnectionManager(engine)

    with manager.connection() as connection:
        assert not connection.closed

    assert connection.closed


def test_connection_closed_on_exception(
    engine: Engine,
) -> None:
    manager = ConnectionManager(engine)

    with (
        pytest.raises(
            RuntimeError,
            match="Simulated failure",
        ),
        manager.connection() as connection,
    ):
        raise RuntimeError("Simulated failure")

    assert connection.closed


def test_connection_acquisition_failure() -> None:
    engine = MagicMock(spec=Engine)

    engine.connect.side_effect = OperationalError(
        None,
        None,
        Exception(2003, "Connection unavailable"),
    )

    manager = ConnectionManager(engine)

    with (
        pytest.raises(
            DatabaseConnectionError,
            match="Unable to acquire",
        ) as captured,
        manager.connection(),
    ):
        pytest.fail("Connection must not be acquired.")

    assert isinstance(
        captured.value.__cause__,
        OperationalError,
    )


def test_engine_disposal() -> None:
    engine = MagicMock(spec=Engine)

    manager = ConnectionManager(engine)

    manager.dispose()

    engine.dispose.assert_called_once()
