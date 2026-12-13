"""Database engine factory tests."""

from pathlib import Path

import pytest
from sqlalchemy.engine import URL
from sqlalchemy.pool import QueuePool

from efdeip.database.engine import create_database_engine
from efdeip.database.exceptions import (
    DatabaseConfigurationError,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def database_url() -> URL:
    return URL.create(
        "mysql+pymysql",
        username="test",
        password="test",
        host="localhost",
        port=3309,
        database="test_database",
    )


def test_engine_creation(
    database_url: URL,
) -> None:
    engine = create_database_engine(database_url)

    try:
        assert engine.dialect.name == "mysql"
        assert isinstance(engine.pool, QueuePool)
        assert engine.pool.size() == 5
        assert engine.hide_parameters is True
    finally:
        engine.dispose()


def test_custom_pool_size(
    database_url: URL,
) -> None:
    engine = create_database_engine(
        database_url,
        pool_size=8,
        max_overflow=4,
    )

    try:
        assert isinstance(engine.pool, QueuePool)
        assert engine.pool.size() == 8
    finally:
        engine.dispose()


def test_invalid_pool_size(
    database_url: URL,
) -> None:
    with pytest.raises(DatabaseConfigurationError):
        create_database_engine(
            database_url,
            pool_size=0,
        )


def test_invalid_overflow(
    database_url: URL,
) -> None:
    with pytest.raises(DatabaseConfigurationError):
        create_database_engine(
            database_url,
            max_overflow=-1,
        )


def test_tls_requires_certificate(
    database_url: URL,
) -> None:
    with pytest.raises(DatabaseConfigurationError):
        create_database_engine(
            database_url,
            ssl_enabled=True,
        )


@pytest.mark.parametrize(
    "parameter",
    [
        "pool_timeout",
        "pool_recycle",
        "connect_timeout",
        "read_timeout",
        "write_timeout",
    ],
)
def test_invalid_timeout(
    database_url: URL,
    parameter: str,
) -> None:
    with pytest.raises(
        DatabaseConfigurationError,
        match="timeouts",
    ):
        create_database_engine(
            database_url,
            **{parameter: 0},
        )


def test_tls_configuration(
    database_url: URL,
    tmp_path: Path,
) -> None:
    ca_file = tmp_path / "ca.pem"

    ca_file.write_text(
        "placeholder certificate",
        encoding="utf-8",
    )

    engine = create_database_engine(
        database_url,
        ssl_enabled=True,
        ssl_ca=ca_file,
    )

    try:
        assert engine.dialect.name == "mysql"
    finally:
        engine.dispose()


def test_tls_certificate_not_found(
    database_url: URL,
    tmp_path: Path,
) -> None:
    with pytest.raises(
        DatabaseConfigurationError,
        match="TLS CA certificate",
    ):
        create_database_engine(
            database_url,
            ssl_enabled=True,
            ssl_ca=tmp_path / "missing.pem",
        )
