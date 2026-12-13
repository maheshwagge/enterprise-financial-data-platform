"""Database repository tests."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from efdeip.database.repository import (
    BaseRepository,
    InfrastructureMetadataRepository,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def engine() -> Iterator[Engine]:
    database_engine = create_engine("sqlite+pysqlite:///:memory:")

    with database_engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE infrastructure_metadata (
                    metadata_key VARCHAR(100) PRIMARY KEY,
                    metadata_value VARCHAR(255) NOT NULL
                )
                """
            )
        )

        connection.execute(
            text(
                """
                INSERT INTO infrastructure_metadata
                    (metadata_key, metadata_value)
                VALUES (:key, :value)
                """
            ),
            [
                {
                    "key": "platform_name",
                    "value": "EFDEIP",
                },
                {
                    "key": "environment",
                    "value": "development",
                },
                {
                    "key": "schema_version",
                    "value": "0.1.0",
                },
                {
                    "key": "database_role",
                    "value": "control",
                },
            ],
        )

    try:
        yield database_engine
    finally:
        database_engine.dispose()


def test_base_repository_fetch_all(
    engine: Engine,
) -> None:
    repository = BaseRepository(engine)

    records = repository.fetch_all("SELECT * FROM infrastructure_metadata")

    assert len(records) == 4


def test_base_repository_fetch_one(
    engine: Engine,
) -> None:
    repository = BaseRepository(engine)

    record = repository.fetch_one(
        """
        SELECT *
        FROM infrastructure_metadata
        WHERE metadata_key = :key
        """,
        {"key": "platform_name"},
    )

    assert record is not None
    assert record["metadata_value"] == "EFDEIP"


def test_base_repository_execute(
    engine: Engine,
) -> None:
    repository = BaseRepository(engine)

    affected = repository.execute(
        """
        INSERT INTO infrastructure_metadata
            (metadata_key, metadata_value)
        VALUES (:key, :value)
        """,
        {
            "key": "test_key",
            "value": "test_value",
        },
    )

    assert affected == 1


def test_get_metadata(engine: Engine) -> None:
    repository = InfrastructureMetadataRepository(engine)

    result = repository.get_metadata("platform_name")

    assert result == {
        "metadata_key": "platform_name",
        "metadata_value": "EFDEIP",
    }


def test_missing_metadata(engine: Engine) -> None:
    repository = InfrastructureMetadataRepository(engine)

    assert repository.get_metadata("unknown_key") is None


def test_get_all_metadata(engine: Engine) -> None:
    repository = InfrastructureMetadataRepository(engine)

    records = repository.get_all_metadata()

    assert len(records) == 4

    keys = [record["metadata_key"] for record in records]

    assert keys == sorted(keys)


def test_repository_parameter_binding(
    engine: Engine,
) -> None:
    repository = InfrastructureMetadataRepository(engine)

    result = repository.get_metadata("' OR 1=1 --")

    assert result is None
