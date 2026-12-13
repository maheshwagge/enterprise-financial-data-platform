"""Database security control tests."""

from collections.abc import Iterator

import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from efdeip.database.engine import create_database_engine
from efdeip.database.exceptions import DatabaseQueryError
from efdeip.database.executor import QueryExecutor
from efdeip.database.url_builder import build_mysql_url

pytestmark = [
    pytest.mark.unit,
    pytest.mark.security,
]


@pytest.fixture
def engine() -> Iterator[Engine]:
    """Create an isolated database for security testing."""

    database_engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        hide_parameters=True,
    )

    with database_engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE security_records (
                    id INTEGER PRIMARY KEY,
                    username VARCHAR(100) NOT NULL,
                    amount INTEGER NOT NULL
                )
                """
            )
        )

        connection.execute(
            text(
                """
                INSERT INTO security_records
                VALUES (1, 'test_user', 1000)
                """
            )
        )

    try:
        yield database_engine
    finally:
        database_engine.dispose()


def test_password_not_exposed_in_url_string() -> None:
    password = "synthetic-test-password"

    url = build_mysql_url(
        host="127.0.0.1",
        port=3309,
        database="efdeip_control",
        username="efdeip_app",
        password=SecretStr(password),
    )

    assert password not in str(url)
    assert "***" in str(url)


def test_password_not_exposed_in_url_repr() -> None:
    password = "synthetic-test-password"

    url = build_mysql_url(
        host="127.0.0.1",
        port=3309,
        database="efdeip_control",
        username="efdeip_app",
        password=SecretStr(password),
    )

    assert password not in repr(url)


def test_secret_string_representation() -> None:
    password = SecretStr("synthetic-test-password")

    assert "synthetic-test-password" not in str(password)
    assert "synthetic-test-password" not in repr(password)


def test_engine_hides_parameters() -> None:
    url = build_mysql_url(
        host="127.0.0.1",
        port=3309,
        database="efdeip_control",
        username="efdeip_app",
        password=SecretStr("synthetic-test-password"),
    )

    database_engine = create_database_engine(url)

    try:
        assert database_engine.hide_parameters is True
        assert database_engine.echo is False
    finally:
        database_engine.dispose()


@pytest.mark.parametrize(
    "payload",
    [
        "' OR 1=1 --",
        "' OR '1'='1",
        "'; DROP TABLE security_records; --",
        "test_user' --",
    ],
)
def test_sql_injection_payload_is_treated_as_data(
    engine: Engine,
    payload: str,
) -> None:
    executor = QueryExecutor(engine)

    result = executor.fetch_all(
        """
        SELECT id, username
        FROM security_records
        WHERE username = :username
        """,
        {"username": payload},
    )

    assert result == []

    count = executor.fetch_one(
        """
        SELECT COUNT(*) AS record_count
        FROM security_records
        """
    )

    assert count is not None
    assert count["record_count"] == 1


def test_sensitive_parameter_not_exposed_in_error(
    engine: Engine,
) -> None:
    executor = QueryExecutor(engine)

    sensitive_value = "synthetic-sensitive-value"

    with pytest.raises(DatabaseQueryError) as captured:
        executor.execute(
            """
            INSERT INTO nonexistent_table
            VALUES (:secret)
            """,
            {"secret": sensitive_value},
        )

    assert sensitive_value not in str(captured.value)

    assert captured.value.__cause__ is not None

    assert sensitive_value not in str(captured.value.__cause__)


def test_parameterized_insert_preserves_literal_value(
    engine: Engine,
) -> None:
    executor = QueryExecutor(engine)

    username = "O'Connor"

    affected = executor.execute(
        """
        INSERT INTO security_records
            (id, username, amount)
        VALUES (:id, :username, :amount)
        """,
        {
            "id": 2,
            "username": username,
            "amount": 500,
        },
    )

    assert affected == 1

    record = executor.fetch_one(
        """
        SELECT username
        FROM security_records
        WHERE id = :id
        """,
        {"id": 2},
    )

    assert record is not None
    assert record["username"] == username
