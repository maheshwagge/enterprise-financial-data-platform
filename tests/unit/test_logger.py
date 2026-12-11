"""Integration-style unit tests for logging handlers."""

import json
import logging
from collections.abc import Iterator
from io import StringIO
from pathlib import Path

import pytest
import structlog

from efdeip.core.config_models import (
    ApplicationConfig,
    LoggingConfig,
    Settings,
)
from efdeip.core.logger import (
    get_logger,
    get_service_logger,
)
from efdeip.core.logging_config import (
    configure_logging,
    shutdown_logging,
)
from efdeip.core.logging_context import (
    clear_log_context,
    pipeline_log_context,
)

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def cleanup_logging(
    capsys: pytest.CaptureFixture[str],
) -> Iterator[None]:
    """Manage logging resources before capture teardown."""

    clear_log_context()

    try:
        yield

    finally:
        try:
            shutdown_logging()

        finally:
            clear_log_context()
            structlog.reset_defaults()


@pytest.fixture
def json_settings() -> Settings:
    return Settings(
        application=ApplicationConfig(log_level="INFO"),
        logging=LoggingConfig(
            format="json",
            console_enabled=True,
            file_enabled=False,
        ),
    )


def test_json_console_logging(
    json_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(
        json_settings,
        tmp_path,
    )

    logger = get_logger("test")

    logger.info(
        "test_event",
        records_read=100,
    )

    output = capsys.readouterr().err
    event = json.loads(output)

    assert event["event"] == "test_event"
    assert event["level"] == "info"
    assert event["records_read"] == 100
    assert event["logger"] == "efdeip.test"
    assert event["timestamp"]


def test_service_metadata(
    json_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(
        json_settings,
        tmp_path,
    )

    logger = get_service_logger(
        "test",
        json_settings,
    )

    logger.info("test_event")

    event = json.loads(capsys.readouterr().err)

    assert event["service"] == "efdeip"
    assert event["environment"] == "development"


def test_context_included_in_logs(
    json_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(
        json_settings,
        tmp_path,
    )

    logger = get_logger("test")

    with pipeline_log_context(
        "transactions",
        pipeline_run_id="run-001",
        correlation_id="corr-001",
    ):
        logger.info("pipeline_started")

    event = json.loads(capsys.readouterr().err)

    assert event["pipeline_run_id"] == "run-001"
    assert event["correlation_id"] == "corr-001"


def test_debug_filtered_at_info_level(
    json_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(
        json_settings,
        tmp_path,
    )

    logger = get_logger("test")

    logger.debug("debug_event")

    assert capsys.readouterr().err == ""


def test_secret_not_in_rendered_output(
    json_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(
        json_settings,
        tmp_path,
    )

    logger = get_logger("test")

    logger.info(
        "connection",
        password="synthetic-secret",
    )

    output = capsys.readouterr().err

    assert "synthetic-secret" not in output
    assert "[REDACTED]" in output


def test_exception_logging(
    json_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(
        json_settings,
        tmp_path,
    )

    logger = get_logger("test")

    try:
        raise ValueError("synthetic-sensitive-message")

    except ValueError:
        logger.exception("operation_failed")

    output = capsys.readouterr().err
    event = json.loads(output)

    assert event["error_type"] == "ValueError"
    assert "synthetic-sensitive-message" not in output


def test_standard_logging_integration(
    json_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(
        json_settings,
        tmp_path,
    )

    logger = logging.getLogger("efdeip.standard")

    logger.warning("standard_event")

    event = json.loads(capsys.readouterr().err)

    assert event["event"] == "standard_event"
    assert event["level"] == "warning"


def test_reconfiguration_does_not_duplicate_logs(
    json_settings: Settings,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(
        json_settings,
        tmp_path,
    )

    configure_logging(
        json_settings,
        tmp_path,
    )

    get_logger("test").info("test_event")

    lines = capsys.readouterr().err.splitlines()

    assert len(lines) == 1


def test_root_handlers_are_preserved(
    json_settings: Settings,
    tmp_path: Path,
) -> None:
    root_logger = logging.getLogger()

    original_handlers = list(root_logger.handlers)

    configure_logging(
        json_settings,
        tmp_path,
    )

    assert root_logger.handlers == original_handlers


def test_file_logging(
    tmp_path: Path,
) -> None:
    settings = Settings(
        logging=LoggingConfig(
            console_enabled=False,
            file_enabled=True,
            file_path="logs/test.log",
        ),
    )

    configure_logging(
        settings,
        tmp_path,
    )

    get_logger("test").info(
        "file_event",
        records_read=500,
    )

    shutdown_logging()

    path = tmp_path / "logs" / "test.log"

    assert path.is_file()

    event = json.loads(path.read_text(encoding="utf-8"))

    assert event["event"] == "file_event"
    assert event["records_read"] == 500


def test_log_rotation(
    tmp_path: Path,
) -> None:
    settings = Settings(
        logging=LoggingConfig(
            console_enabled=False,
            file_enabled=True,
            file_path="logs/rotation.log",
            max_bytes=1024,
            backup_count=2,
        ),
    )

    configure_logging(
        settings,
        tmp_path,
    )

    logger = get_logger("rotation")

    for index in range(100):
        logger.info(
            "rotation_test",
            sequence=index,
            detail="x" * 200,
        )

    shutdown_logging()

    directory = tmp_path / "logs"

    assert (directory / "rotation.log").is_file()

    assert (directory / "rotation.log.1").is_file()

    assert (directory / "rotation.log.2").is_file()

    assert not (directory / "rotation.log.3").exists()


def test_console_format(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = Settings(
        logging=LoggingConfig(
            format="console",
        ),
    )

    configure_logging(
        settings,
        tmp_path,
    )

    get_logger("test").info("console_event")

    assert "console_event" in (capsys.readouterr().err)


def test_logger_namespace() -> None:
    logger = get_logger("efdeip.ingestion")

    assert logger is not None


def test_shutdown_removes_handlers(
    json_settings: Settings,
    tmp_path: Path,
) -> None:
    configure_logging(
        json_settings,
        tmp_path,
    )

    shutdown_logging()

    assert logging.getLogger("efdeip").handlers == []


def test_shutdown_handles_closed_stream() -> None:
    """Verify shutdown tolerates an already closed stream."""

    stream = StringIO()

    handler = logging.StreamHandler(stream)

    application_logger = logging.getLogger("efdeip")
    application_logger.addHandler(handler)

    stream.close()

    shutdown_logging()

    assert handler not in application_logger.handlers


def test_shutdown_is_idempotent(
    json_settings: Settings,
    tmp_path: Path,
) -> None:
    """Verify repeated shutdown calls are safe."""

    configure_logging(
        json_settings,
        tmp_path,
    )

    shutdown_logging()
    shutdown_logging()
    shutdown_logging()

    assert logging.getLogger("efdeip").handlers == []


def test_shutdown_preserves_open_console_stream() -> None:
    """Verify shutdown does not close external streams."""

    stream = StringIO()

    try:
        handler = logging.StreamHandler(stream)

        application_logger = logging.getLogger("efdeip")
        application_logger.addHandler(handler)

        shutdown_logging()

        assert not stream.closed
        assert handler not in application_logger.handlers

    finally:
        stream.close()


def test_shutdown_before_first_file_log(
    tmp_path: Path,
) -> None:
    """Verify unused delayed file handlers close safely."""

    settings = Settings(
        logging=LoggingConfig(
            console_enabled=False,
            file_enabled=True,
            file_path="logs/unused.log",
        ),
    )

    configure_logging(
        settings,
        tmp_path,
    )

    shutdown_logging()

    assert logging.getLogger("efdeip").handlers == []

    assert not (tmp_path / "logs" / "unused.log").exists()
