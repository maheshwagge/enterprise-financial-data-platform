"""Context management for structured logging."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from uuid import uuid4

from structlog.contextvars import (
    bind_contextvars,
    bound_contextvars,
    clear_contextvars,
    get_contextvars,
    unbind_contextvars,
)


def generate_correlation_id() -> str:
    """Generate a unique correlation identifier."""

    return str(uuid4())


def generate_pipeline_run_id() -> str:
    """Generate a unique pipeline execution identifier."""

    return str(uuid4())


def bind_log_context(**values: Any) -> None:
    """Bind values to the current execution context."""

    bind_contextvars(**values)


def unbind_log_context(*keys: str) -> None:
    """Remove selected values from the current context."""

    unbind_contextvars(*keys)


def clear_log_context() -> None:
    """Remove all structured logging context."""

    clear_contextvars()


def get_log_context() -> dict[str, Any]:
    """Return the current structured logging context."""

    return dict(get_contextvars())


@contextmanager
def log_context(**values: Any) -> Iterator[None]:
    """Temporarily bind logging context and restore it on exit."""

    with bound_contextvars(**values):
        yield


@contextmanager
def pipeline_log_context(
    pipeline_name: str,
    pipeline_run_id: str | None = None,
    correlation_id: str | None = None,
) -> Iterator[str]:
    """Create an isolated logging scope for a pipeline run."""

    existing_context = get_log_context()

    existing_correlation_id = existing_context.get("correlation_id")

    inherited_id = existing_correlation_id if isinstance(existing_correlation_id, str) else None

    resolved_correlation_id = correlation_id or inherited_id or generate_correlation_id()

    resolved_run_id = pipeline_run_id or generate_pipeline_run_id()

    with log_context(
        pipeline_name=pipeline_name,
        pipeline_run_id=resolved_run_id,
        correlation_id=resolved_correlation_id,
    ):
        yield resolved_run_id


@contextmanager
def batch_log_context(
    batch_id: str,
) -> Iterator[None]:
    """Temporarily associate logs with a processing batch."""

    with log_context(batch_id=batch_id):
        yield
