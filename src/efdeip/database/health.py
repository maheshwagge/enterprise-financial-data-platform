"""Database health verification."""

from dataclasses import dataclass
from time import perf_counter

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError


@dataclass(frozen=True, slots=True)
class DatabaseHealth:
    healthy: bool
    latency_ms: float
    database: str | None
    error_type: str | None = None


def check_database_health(
    engine: Engine,
) -> DatabaseHealth:
    """Verify authenticated database connectivity."""

    started_at = perf_counter()

    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1, DATABASE()")).one()

            return DatabaseHealth(
                healthy=result[0] == 1,
                latency_ms=round(
                    (perf_counter() - started_at) * 1000,
                    2,
                ),
                database=str(result[1]),
            )

    except SQLAlchemyError as exc:
        return DatabaseHealth(
            healthy=False,
            latency_ms=round(
                (perf_counter() - started_at) * 1000,
                2,
            ),
            database=None,
            error_type=type(exc).__name__,
        )
