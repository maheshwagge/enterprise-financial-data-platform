"""SQLAlchemy engine creation and connection pooling."""

from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine
from sqlalchemy.pool import QueuePool

from efdeip.database.exceptions import DatabaseConfigurationError


def create_database_engine(
    url: URL,
    *,
    pool_size: int = 5,
    max_overflow: int = 10,
    pool_timeout: int = 30,
    pool_recycle: int = 300,
    connect_timeout: int = 10,
    read_timeout: int = 60,
    write_timeout: int = 60,
    ssl_enabled: bool = False,
    ssl_ca: Path | None = None,
) -> Engine:
    """Create a reusable MySQL database engine."""

    if pool_size < 1:
        raise DatabaseConfigurationError("Pool size must be positive.")

    if max_overflow < 0:
        raise DatabaseConfigurationError("Maximum overflow must not be negative.")

    timeouts = (
        pool_timeout,
        pool_recycle,
        connect_timeout,
        read_timeout,
        write_timeout,
    )

    if any(value <= 0 for value in timeouts):
        raise DatabaseConfigurationError("Database timeouts must be positive.")

    connect_args: dict[str, Any] = {
        "connect_timeout": connect_timeout,
        "read_timeout": read_timeout,
        "write_timeout": write_timeout,
        "charset": "utf8mb4",
        "init_command": "SET time_zone = '+00:00'",
    }

    if ssl_enabled:
        if ssl_ca is None or not ssl_ca.is_file():
            raise DatabaseConfigurationError("A valid TLS CA certificate is required.")

        connect_args.update(
            {
                "ssl_ca": str(ssl_ca),
                "ssl_verify_cert": True,
                "ssl_verify_identity": True,
            }
        )

    return create_engine(
        url,
        poolclass=QueuePool,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_timeout=pool_timeout,
        pool_recycle=pool_recycle,
        pool_pre_ping=True,
        pool_reset_on_return="rollback",
        connect_args=connect_args,
        echo=False,
        hide_parameters=True,
    )
