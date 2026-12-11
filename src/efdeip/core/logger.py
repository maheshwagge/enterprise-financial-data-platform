"""Reusable structured logger factory."""

from typing import cast

import structlog
from structlog.stdlib import BoundLogger

from efdeip.core.config_models import Settings


def get_logger(name: str) -> BoundLogger:
    """Return a logger within the EFDEIP namespace."""

    logger_name = name if name == "efdeip" or name.startswith("efdeip.") else f"efdeip.{name}"

    return cast(
        BoundLogger,
        structlog.get_logger(logger_name),
    )


def get_service_logger(
    name: str,
    settings: Settings,
) -> BoundLogger:
    """Return a logger with application metadata."""

    return get_logger(name).bind(
        service=settings.application.name,
        environment=settings.application.environment,
        application_version=settings.application.version,
    )
