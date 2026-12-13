"""Secure SQLAlchemy database URL construction."""

from pydantic import SecretStr
from sqlalchemy.engine import URL

from efdeip.database.exceptions import (
    DatabaseConfigurationError,
)


def build_mysql_url(
    *,
    host: str,
    port: int,
    database: str,
    username: str,
    password: SecretStr,
) -> URL:
    """Construct a MySQL connection URL safely."""

    if not host.strip():
        raise DatabaseConfigurationError("Database host must not be empty.")

    if not 1 <= port <= 65535:
        raise DatabaseConfigurationError("Database port must be between 1 and 65535.")

    if not database.strip():
        raise DatabaseConfigurationError("Database name must not be empty.")

    if not username.strip():
        raise DatabaseConfigurationError("Database username must not be empty.")

    if not password.get_secret_value():
        raise DatabaseConfigurationError("Database password must not be empty.")

    return URL.create(
        drivername="mysql+pymysql",
        username=username,
        password=password.get_secret_value(),
        host=host,
        port=port,
        database=database,
        query={
            "charset": "utf8mb4",
        },
    )
