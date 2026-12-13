"""Parameterized SQL execution and batch operations."""

from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from efdeip.database.exceptions import DatabaseQueryError

type Parameters = Mapping[str, Any]
type Record = dict[str, Any]


class QueryExecutor:
    """Execute parameterized database operations."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def fetch_all(
        self,
        query: str,
        parameters: Parameters | None = None,
    ) -> list[Record]:
        """Return all matching records."""

        try:
            with self.engine.connect() as connection:
                result = connection.execute(
                    text(query),
                    dict(parameters or {}),
                )

                return [dict(row) for row in result.mappings()]

        except SQLAlchemyError as exc:
            raise DatabaseQueryError("Database fetch operation failed.") from exc

    def fetch_one(
        self,
        query: str,
        parameters: Parameters | None = None,
    ) -> Record | None:
        """Return the first matching record."""

        try:
            with self.engine.connect() as connection:
                result = connection.execute(
                    text(query),
                    dict(parameters or {}),
                )

                row = result.mappings().first()

                return dict(row) if row is not None else None

        except SQLAlchemyError as exc:
            raise DatabaseQueryError("Database fetch operation failed.") from exc

    def execute(
        self,
        query: str,
        parameters: Parameters | None = None,
    ) -> int:
        """Execute a transactional write."""

        try:
            with self.engine.begin() as connection:
                result = connection.execute(
                    text(query),
                    dict(parameters or {}),
                )

                return result.rowcount

        except SQLAlchemyError as exc:
            raise DatabaseQueryError("Database write operation failed.") from exc

    def execute_many(
        self,
        query: str,
        records: Sequence[Parameters],
        *,
        batch_size: int = 1000,
    ) -> int:
        """Execute batched writes in one transaction."""

        if batch_size < 1:
            raise ValueError("batch_size must be positive.")

        if not records:
            return 0

        total_affected = 0

        try:
            with self.engine.begin() as connection:
                for start in range(
                    0,
                    len(records),
                    batch_size,
                ):
                    batch = [dict(record) for record in records[start : start + batch_size]]

                    result = connection.execute(
                        text(query),
                        batch,
                    )

                    if result.rowcount < 0:
                        raise DatabaseQueryError("Affected row count unavailable.")

                    total_affected += result.rowcount

            return total_affected

        except SQLAlchemyError as exc:
            raise DatabaseQueryError("Database bulk operation failed.") from exc

    def stream_batches(
        self,
        query: str,
        parameters: Parameters | None = None,
        *,
        batch_size: int = 1000,
    ) -> Iterator[list[Record]]:
        """Stream query results in bounded batches."""

        if batch_size < 1:
            raise ValueError("batch_size must be positive.")

        try:
            with self.engine.connect() as connection:
                streaming_connection = connection.execution_options(yield_per=batch_size)

                with streaming_connection.execute(
                    text(query),
                    dict(parameters or {}),
                ) as result:
                    for partition in result.mappings().partitions(batch_size):
                        yield [dict(row) for row in partition]

        except SQLAlchemyError as exc:
            raise DatabaseQueryError("Database streaming operation failed.") from exc
