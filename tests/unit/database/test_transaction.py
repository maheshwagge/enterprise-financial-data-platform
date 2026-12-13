"""Transaction commit and rollback tests."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from efdeip.database.exceptions import DatabaseTransactionError
from efdeip.database.transaction import TransactionManager

pytestmark = pytest.mark.unit


@pytest.fixture
def engine() -> Iterator[Engine]:
    database_engine = create_engine("sqlite+pysqlite:///:memory:")

    with database_engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE test_records (
                    id INTEGER PRIMARY KEY,
                    amount INTEGER NOT NULL
                )
                """
            )
        )

    try:
        yield database_engine
    finally:
        database_engine.dispose()


def test_transaction_commit(
    engine: Engine,
) -> None:
    manager = TransactionManager(engine)

    with manager.transaction() as connection:
        connection.execute(text("INSERT INTO test_records VALUES (1, 100)"))

    with engine.connect() as connection:
        count = connection.execute(text("SELECT COUNT(*) FROM test_records")).scalar_one()

    assert count == 1


def test_transaction_rollback(
    engine: Engine,
) -> None:
    manager = TransactionManager(engine)

    with pytest.raises(RuntimeError), manager.transaction() as connection:
        connection.execute(text("INSERT INTO test_records VALUES (1, 100)"))

        raise RuntimeError("Simulated failure")

    with engine.connect() as connection:
        count = connection.execute(text("SELECT COUNT(*) FROM test_records")).scalar_one()

    assert count == 0


def test_transaction_database_error(
    engine: Engine,
) -> None:
    manager = TransactionManager(engine)

    with (
        pytest.raises(
            DatabaseTransactionError,
            match="Database transaction failed",
        ) as captured,
        manager.transaction() as connection,
    ):
        connection.execute(text("INSERT INTO test_records VALUES (1, 100)"))

        connection.execute(text("INSERT INTO test_records VALUES (1, 200)"))

    assert isinstance(
        captured.value.__cause__,
        IntegrityError,
    )

    with engine.connect() as connection:
        count = connection.execute(text("SELECT COUNT(*) FROM test_records")).scalar_one()

    assert count == 0
