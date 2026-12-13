"""Database connection pool metrics."""

from dataclasses import dataclass

from sqlalchemy.engine import Engine
from sqlalchemy.pool import QueuePool


@dataclass(frozen=True, slots=True)
class PoolMetrics:
    pool_size: int
    checked_in: int
    checked_out: int
    overflow: int


def collect_pool_metrics(
    engine: Engine,
) -> PoolMetrics:
    """Collect QueuePool runtime metrics."""

    pool = engine.pool

    if not isinstance(pool, QueuePool):
        raise TypeError("Pool metrics require SQLAlchemy QueuePool.")

    return PoolMetrics(
        pool_size=pool.size(),
        checked_in=pool.checkedin(),
        checked_out=pool.checkedout(),
        overflow=max(0, pool.overflow()),
    )
