"""MySQL database integration test fixtures."""

import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from efdeip.core.config import get_settings
from efdeip.database.engine import create_database_engine
from efdeip.database.url_builder import build_mysql_url

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CONFIG_DIR = PROJECT_ROOT / "configs"


@pytest.fixture(scope="module")
def mysql_engine() -> Iterator[Engine]:
    """Create a reusable MySQL engine for integration tests."""

    if os.getenv("EFDEIP_RUN_DB_TESTS") != "1":
        pytest.skip("MySQL integration tests disabled. Set EFDEIP_RUN_DB_TESTS=1 to enable.")

    settings = get_settings(config_dir=CONFIG_DIR)
    mysql = settings.mysql

    # Restrict integration tests to the local development database.
    if mysql.host not in {"127.0.0.1", "localhost", "::1"}:
        pytest.fail("Database integration tests require a local MySQL host.")

    if mysql.database != "efdeip_control":
        pytest.fail("Database integration tests require the efdeip_control database.")

    url = build_mysql_url(
        host=mysql.host,
        port=mysql.port,
        database=mysql.database,
        username=mysql.user,
        password=mysql.password,
    )

    engine = create_database_engine(
        url,
        pool_size=mysql.pool_size,
        max_overflow=mysql.max_overflow,
        connect_timeout=mysql.connect_timeout,
        pool_recycle=mysql.pool_recycle,
        ssl_enabled=mysql.ssl_enabled,
    )

    try:
        # Verify authenticated connectivity before running tests.
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()

            if result != 1:
                pytest.fail("MySQL connectivity verification failed.")

        yield engine

    finally:
        engine.dispose()


@pytest.fixture
def mysql_test_table(
    mysql_engine: Engine,
) -> Iterator[str]:
    """Create and remove an isolated MySQL integration test table."""

    table_name = f"test_db_{uuid4().hex}"

    with mysql_engine.begin() as connection:
        connection.execute(
            text(
                f"""
                CREATE TABLE `{table_name}` (
                    id BIGINT PRIMARY KEY,
                    amount DECIMAL(19, 4) NOT NULL,
                    description VARCHAR(255) NOT NULL
                ) ENGINE=InnoDB
                """
            )
        )

    try:
        yield table_name

    finally:
        with mysql_engine.begin() as connection:
            connection.execute(text(f"DROP TABLE IF EXISTS `{table_name}`"))
