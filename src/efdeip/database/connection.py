"""Database connection lifecycle management."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from efdeip.database.exceptions import DatabaseConnectionError


class ConnectionManager:
    """Manage database connections."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    @contextmanager
    def connection(self) -> Iterator[Connection]:
        """Acquire and release a database connection."""

        try:
            connection = self.engine.connect()
        except SQLAlchemyError as exc:
            raise DatabaseConnectionError("Unable to acquire database connection.") from exc

        with connection:
            yield connection

    def dispose(self) -> None:
        """Dispose idle connections in the current pool."""

        self.engine.dispose()
