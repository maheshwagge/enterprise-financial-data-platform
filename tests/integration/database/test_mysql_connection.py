"""Real MySQL connectivity integration tests."""

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from efdeip.database.executor import QueryExecutor
from efdeip.database.health import check_database_health
from efdeip.database.metrics import collect_pool_metrics
from efdeip.database.repository import InfrastructureMetadataRepository

pytestmark = pytest.mark.integration


def test_mysql_health(mysql_engine: Engine) -> None:
    """Verify authenticated MySQL connectivity."""

    health = check_database_health(mysql_engine)

    assert health.healthy is True
    assert health.database == "efdeip_control"
    assert health.latency_ms >= 0
    assert health.error_type is None


def test_mysql_query_execution(mysql_engine: Engine) -> None:
    """Verify SQL execution against the actual MySQL server."""

    executor = QueryExecutor(mysql_engine)

    result = executor.fetch_one("SELECT 1 AS result")

    assert result is not None
    assert result["result"] == 1


def test_mysql_infrastructure_metadata(
    mysql_engine: Engine,
) -> None:
    """Verify infrastructure initialization metadata."""

    repository = InfrastructureMetadataRepository(mysql_engine)

    record = repository.get_metadata("platform_name")

    assert record is not None
    assert record["metadata_key"] == "platform_name"
    assert record["metadata_value"] == "EFDEIP"


def test_mysql_connection_pool(
    mysql_engine: Engine,
) -> None:
    """Verify connection checkout and return behavior."""

    initial_metrics = collect_pool_metrics(mysql_engine)

    assert initial_metrics.checked_out == 0

    with mysql_engine.connect() as connection:
        result = connection.execute(text("SELECT 1")).scalar_one()

        assert result == 1

        active_metrics = collect_pool_metrics(mysql_engine)

        assert active_metrics.checked_out >= 1

    final_metrics = collect_pool_metrics(mysql_engine)

    assert final_metrics.checked_out == 0
    assert final_metrics.checked_in >= 1
