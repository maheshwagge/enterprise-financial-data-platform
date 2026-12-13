"""SQLAlchemy ORM session management."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from efdeip.database.exceptions import DatabaseTransactionError


class SessionManager:
    """Manage transactional ORM sessions."""

    def __init__(self, engine: Engine) -> None:
        self._factory = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Provide a transactional ORM session."""

        try:
            with self._factory.begin() as session:
                yield session

        except SQLAlchemyError as exc:
            raise DatabaseTransactionError("Database session transaction failed.") from exc
