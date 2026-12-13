"""Query executor tests."""

from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from efdeip.database.exceptions import DatabaseQueryError
from efdeip.database.executor import QueryExecutor

pytestmark = pytest.mark.unit


@pytest.fixture
def executor() -> Iterator[QueryExecutor]:
    engine = create_engine("sqlite+pysqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE records (
                    id INTEGER PRIMARY KEY,
                    amount INTEGER NOT NULL
                )
                """
            )
        )

    try:
        yield QueryExecutor(engine)
    finally:
        engine.dispose()


def test_insert_and_fetch(
    executor: QueryExecutor,
) -> None:
    affected = executor.execute(
        "INSERT INTO records VALUES (:id, :amount)",
        {"id": 1, "amount": 500},
    )

    assert affected == 1

    record = executor.fetch_one(
        "SELECT * FROM records WHERE id = :id",
        {"id": 1},
    )

    assert record == {"id": 1, "amount": 500}


def test_fetch_missing_record(
    executor: QueryExecutor,
) -> None:
    assert executor.fetch_one("SELECT * FROM records") is None


def test_bulk_insert(
    executor: QueryExecutor,
) -> None:
    records = [{"id": index, "amount": index * 100} for index in range(1, 101)]

    affected = executor.execute_many(
        "INSERT INTO records VALUES (:id, :amount)",
        records,
        batch_size=20,
    )

    assert affected == 100

    result = executor.fetch_all("SELECT * FROM records")

    assert len(result) == 100


def test_empty_bulk_insert(
    executor: QueryExecutor,
) -> None:
    assert (
        executor.execute_many(
            "INSERT INTO records VALUES (:id, :amount)",
            [],
        )
        == 0
    )


def test_streaming_batches(
    executor: QueryExecutor,
) -> None:
    executor.execute_many(
        "INSERT INTO records VALUES (:id, :amount)",
        [{"id": index, "amount": 100} for index in range(1, 26)],
    )

    batches = list(
        executor.stream_batches(
            "SELECT * FROM records ORDER BY id",
            batch_size=10,
        )
    )

    assert [len(batch) for batch in batches] == [
        10,
        10,
        5,
    ]


def test_parameterized_query(
    executor: QueryExecutor,
) -> None:
    executor.execute(
        "INSERT INTO records VALUES (:id, :amount)",
        {"id": 1, "amount": 100},
    )

    result = executor.fetch_all(
        "SELECT * FROM records WHERE id = :id",
        {"id": "1 OR 1=1"},
    )

    assert result == []


@pytest.mark.parametrize(
    "method",
    ["fetch_all", "fetch_one", "execute"],
)
def test_invalid_sql(
    executor: QueryExecutor,
    method: str,
) -> None:
    operation = getattr(executor, method)

    with pytest.raises(DatabaseQueryError):
        operation("INVALID SQL STATEMENT")


@pytest.mark.parametrize("batch_size", [0, -1])
def test_invalid_bulk_batch_size(
    executor: QueryExecutor,
    batch_size: int,
) -> None:
    with pytest.raises(
        ValueError,
        match="batch_size",
    ):
        executor.execute_many(
            "INSERT INTO records VALUES (:id, :amount)",
            [{"id": 1, "amount": 100}],
            batch_size=batch_size,
        )


def test_bulk_insert_rollback(
    executor: QueryExecutor,
) -> None:
    records = [
        {"id": 1, "amount": 100},
        {"id": 2, "amount": 200},
        {"id": 1, "amount": 300},
    ]

    with pytest.raises(DatabaseQueryError):
        executor.execute_many(
            "INSERT INTO records VALUES (:id, :amount)",
            records,
            batch_size=1,
        )

    result = executor.fetch_all("SELECT * FROM records")

    assert result == []


def test_bulk_rowcount_unavailable() -> None:
    engine = MagicMock(spec=Engine)

    connection = engine.begin.return_value.__enter__.return_value

    connection.execute.return_value.rowcount = -1

    executor = QueryExecutor(engine)

    with pytest.raises(
        DatabaseQueryError,
        match="Affected row count unavailable",
    ):
        executor.execute_many(
            "INSERT INTO records VALUES (:id, :amount)",
            [{"id": 1, "amount": 100}],
        )


def test_streaming_invalid_sql(
    executor: QueryExecutor,
) -> None:
    with pytest.raises(DatabaseQueryError):
        list(executor.stream_batches("SELECT * FROM nonexistent_table"))


@pytest.mark.parametrize("batch_size", [0, -1])
def test_invalid_streaming_batch_size(
    executor: QueryExecutor,
    batch_size: int,
) -> None:
    with pytest.raises(
        ValueError,
        match="batch_size",
    ):
        list(
            executor.stream_batches(
                "SELECT * FROM records",
                batch_size=batch_size,
            )
        )


def test_query_exception_chaining(
    executor: QueryExecutor,
) -> None:
    with pytest.raises(DatabaseQueryError) as captured:
        executor.fetch_all("SELECT * FROM nonexistent_table")

    assert isinstance(
        captured.value.__cause__,
        SQLAlchemyError,
    )
