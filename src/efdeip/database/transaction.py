"""Database transaction management."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from efdeip.database.exceptions import DatabaseTransactionError


class TransactionManager:
    """Manage atomic database transactions."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        """Commit on success and roll back on failure."""

        try:
            with self.engine.begin() as connection:
                yield connection

        except SQLAlchemyError as exc:
            raise DatabaseTransactionError("Database transaction failed.") from exc
