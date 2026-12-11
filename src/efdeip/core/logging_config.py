"""Central configuration for structured logging."""

import logging
import sys
from functools import partial
from logging.handlers import RotatingFileHandler
from pathlib import Path

import structlog
from structlog.stdlib import ProcessorFormatter
from structlog.typing import Processor

from efdeip.core.config_models import Settings
from efdeip.core.logging_processors import (
    redact_sensitive_data,
    sanitize_exception,
)


def build_shared_processors(
    settings: Settings,
) -> list[Processor]:
    """Build processors shared by application loggers."""

    return [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(
            fmt="iso",
            utc=True,
        ),
        partial(
            sanitize_exception,
            include_frames=(settings.logging.include_exception_frames),
        ),
    ]


def build_formatter(
    settings: Settings,
    *,
    json_output: bool,
) -> ProcessorFormatter:
    """Build a safe formatter for a logging handler."""

    renderer: Processor

    if json_output:
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(
            colors=False,
        )

    return ProcessorFormatter(
        foreign_pre_chain=build_shared_processors(settings),
        processors=[
            ProcessorFormatter.remove_processors_meta,
            redact_sensitive_data,
            renderer,
        ],
        keep_exc_info=False,
        keep_stack_info=False,
    )


def build_console_handler(
    settings: Settings,
) -> logging.Handler:
    """Create the application console handler."""

    handler = logging.StreamHandler(sys.stderr)

    handler.setFormatter(
        build_formatter(
            settings,
            json_output=(settings.logging.format == "json"),
        )
    )

    return handler


def build_file_handler(
    settings: Settings,
    project_root: Path,
) -> logging.Handler:
    """Create a rotating structured JSON file handler."""

    file_path = Path(settings.logging.file_path)

    if not file_path.is_absolute():
        file_path = project_root / file_path

    file_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    handler = RotatingFileHandler(
        filename=file_path,
        maxBytes=settings.logging.max_bytes,
        backupCount=settings.logging.backup_count,
        encoding="utf-8",
        delay=True,
    )

    handler.setFormatter(
        build_formatter(
            settings,
            json_output=True,
        )
    )

    return handler


def configure_logging(
    settings: Settings,
    project_root: Path,
) -> None:
    """Configure EFDEIP structured logging."""

    level = getattr(
        logging,
        settings.application.log_level,
    )

    handlers: list[logging.Handler] = []

    try:
        if settings.logging.console_enabled:
            handlers.append(build_console_handler(settings))

        if settings.logging.file_enabled:
            handlers.append(
                build_file_handler(
                    settings,
                    project_root,
                )
            )

    except Exception:
        for handler in handlers:
            handler.close()

        raise

    application_logger = logging.getLogger("efdeip")

    for old_handler in list(application_logger.handlers):
        application_logger.removeHandler(old_handler)
        old_handler.close()

    for handler in handlers:
        handler.setLevel(level)
        application_logger.addHandler(handler)

    application_logger.setLevel(level)

    # Avoid duplicate output through root logging handlers.
    application_logger.propagate = False

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *build_shared_processors(settings),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=False,
    )


def shutdown_logging() -> None:
    """Safely release EFDEIP logging handlers."""

    application_logger = logging.getLogger("efdeip")

    for handler in list(application_logger.handlers):
        application_logger.removeHandler(handler)

        try:
            if isinstance(handler, logging.StreamHandler):
                stream = handler.stream

                if stream is not None and not stream.closed:
                    handler.flush()
            else:
                handler.flush()

        finally:
            handler.close()
