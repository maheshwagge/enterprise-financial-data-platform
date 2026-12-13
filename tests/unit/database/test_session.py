"""ORM session lifecycle and transaction tests."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from efdeip.database.exceptions import DatabaseTransactionError
from efdeip.database.session import SessionManager

pytestmark = pytest.mark.unit


@pytest.fixture
def engine() -> Iterator[Engine]:
    database_engine = create_engine("sqlite+pysqlite:///:memory:")

    with database_engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE session_records (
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


def test_session_query(engine: Engine) -> None:
    manager = SessionManager(engine)

    with manager.session() as session:
        result = session.execute(text("SELECT 1")).scalar_one()

    assert result == 1


def test_session_commit(engine: Engine) -> None:
    manager = SessionManager(engine)

    with manager.session() as session:
        session.execute(text("INSERT INTO session_records VALUES (1, 500)"))

    with engine.connect() as connection:
        count = connection.execute(text("SELECT COUNT(*) FROM session_records")).scalar_one()

    assert count == 1


def test_session_rollback(engine: Engine) -> None:
    manager = SessionManager(engine)

    with pytest.raises(RuntimeError), manager.session() as session:
        session.execute(text("INSERT INTO session_records VALUES (1, 500)"))

        raise RuntimeError("Rollback required")

    with engine.connect() as connection:
        count = connection.execute(text("SELECT COUNT(*) FROM session_records")).scalar_one()

    assert count == 0


def test_session_database_error(engine: Engine) -> None:
    manager = SessionManager(engine)

    with (
        pytest.raises(
            DatabaseTransactionError,
            match="Database session transaction failed",
        ) as captured,
        manager.session() as session,
    ):
        session.execute(text("INSERT INTO session_records VALUES (1, 500)"))

        session.execute(text("INSERT INTO session_records VALUES (1, 600)"))

    assert isinstance(
        captured.value.__cause__,
        IntegrityError,
    )

    with engine.connect() as connection:
        count = connection.execute(text("SELECT COUNT(*) FROM session_records")).scalar_one()

    assert count == 0


def test_sessions_are_independent(engine: Engine) -> None:
    manager = SessionManager(engine)

    with manager.session() as first_session:
        pass

    with manager.session() as second_session:
        pass

    assert first_session is not second_session
