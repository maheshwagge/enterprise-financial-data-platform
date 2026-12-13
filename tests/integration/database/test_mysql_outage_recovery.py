"""Controlled MySQL outage and recovery integration tests."""

import os
import subprocess
import time
from pathlib import Path

import pytest
from sqlalchemy.engine import Engine

from efdeip.database.exceptions import (
    DatabaseQueryError,
    DatabaseRetryExhaustedError,
)
from efdeip.database.executor import QueryExecutor
from efdeip.database.health import check_database_health
from efdeip.database.metrics import collect_pool_metrics
from efdeip.database.retry import execute_with_retry

pytestmark = [
    pytest.mark.integration,
    pytest.mark.recovery,
    pytest.mark.timeout(360),
]

PROJECT_ROOT = Path(__file__).resolve().parents[3]

COMPOSE_FILE = PROJECT_ROOT / "infrastructure/docker/compose.yaml"

ENV_FILE = PROJECT_ROOT / ".env"


def compose_command(*args: str) -> str:
    """Execute a project-scoped Docker Compose command."""

    command = [
        "docker",
        "compose",
        "--project-name",
        "efdeip",
        "--env-file",
        str(ENV_FILE),
        "--file",
        str(COMPOSE_FILE),
        *args,
    ]

    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=90,
    )

    return result.stdout.strip()


def wait_for_database(
    engine: Engine,
    *,
    timeout: float = 120.0,
    interval: float = 3.0,
) -> None:
    """Wait until authenticated database access is restored."""

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        health = check_database_health(engine)

        if health.healthy:
            return

        remaining = deadline - time.monotonic()

        if remaining <= 0:
            break

        time.sleep(min(interval, remaining))

    raise TimeoutError("MySQL did not recover within the configured timeout.")


@pytest.fixture
def outage_enabled() -> None:
    """Require explicit permission for disruptive testing."""

    if os.getenv("EFDEIP_RUN_DB_OUTAGE_TESTS") != "1":
        pytest.skip("MySQL outage testing is disabled.")


def test_mysql_outage_and_recovery(
    outage_enabled: None,
    mysql_engine: Engine,
) -> None:
    """Verify outage detection and recovery using the same engine."""

    executor = QueryExecutor(mysql_engine)

    initial_health = check_database_health(mysql_engine)

    assert initial_health.healthy

    baseline = executor.fetch_all(
        """
        SELECT metadata_key, metadata_value
        FROM infrastructure_metadata
        ORDER BY metadata_key
        """
    )

    assert baseline

    try:
        compose_command("stop", "mysql")

        failed_health = check_database_health(mysql_engine)

        assert not failed_health.healthy

        with pytest.raises(DatabaseQueryError):
            executor.fetch_one("SELECT 1 AS result")

        with pytest.raises(DatabaseRetryExhaustedError):
            execute_with_retry(
                lambda: executor.fetch_one("SELECT 1 AS result"),
                max_attempts=2,
                initial_delay=0.1,
                max_delay=0.2,
            )

    finally:
        compose_command("start", "mysql")

        wait_for_database(mysql_engine)

    recovered_health = check_database_health(mysql_engine)

    assert recovered_health.healthy

    result = execute_with_retry(
        lambda: executor.fetch_one("SELECT 1 AS result"),
        max_attempts=3,
        initial_delay=0.5,
        max_delay=2.0,
    )

    assert result is not None
    assert result["result"] == 1

    recovered_metadata = executor.fetch_all(
        """
        SELECT metadata_key, metadata_value
        FROM infrastructure_metadata
        ORDER BY metadata_key
        """
    )

    assert recovered_metadata == baseline

    metrics = collect_pool_metrics(mysql_engine)

    assert metrics.checked_out == 0
