"""Database health monitoring tests."""

from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from efdeip.database.health import check_database_health

pytestmark = pytest.mark.unit


def test_healthy_database() -> None:
    engine = MagicMock(spec=Engine)

    connection = engine.connect.return_value.__enter__.return_value

    connection.execute.return_value.one.return_value = (
        1,
        "efdeip_control",
    )

    health = check_database_health(engine)

    assert health.healthy is True
    assert health.database == "efdeip_control"
    assert health.latency_ms >= 0
    assert health.error_type is None

    connection.execute.assert_called_once()


def test_unexpected_health_result() -> None:
    engine = MagicMock(spec=Engine)

    connection = engine.connect.return_value.__enter__.return_value

    connection.execute.return_value.one.return_value = (
        0,
        "efdeip_control",
    )

    health = check_database_health(engine)

    assert health.healthy is False


def test_database_connection_failure() -> None:
    engine = MagicMock(spec=Engine)

    engine.connect.side_effect = OperationalError(
        None,
        None,
        Exception(2003, "Connection refused"),
    )

    health = check_database_health(engine)

    assert health.healthy is False
    assert health.database is None
    assert health.error_type == "OperationalError"
    assert health.latency_ms >= 0


def test_database_query_failure() -> None:
    engine = MagicMock(spec=Engine)

    connection = engine.connect.return_value.__enter__.return_value

    connection.execute.side_effect = OperationalError(
        None,
        None,
        Exception(2013, "Connection lost"),
    )

    health = check_database_health(engine)

    assert health.healthy is False
    assert health.error_type == "OperationalError"


def test_health_check_releases_connection() -> None:
    engine = MagicMock(spec=Engine)

    context = engine.connect.return_value
    connection = context.__enter__.return_value

    connection.execute.return_value.one.return_value = (
        1,
        "efdeip_control",
    )

    check_database_health(engine)

    context.__exit__.assert_called_once()
