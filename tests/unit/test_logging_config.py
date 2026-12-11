"""Unit tests for logging configuration."""

import pytest
from pydantic import ValidationError

from efdeip.core.config_models import (
    ApplicationConfig,
    KafkaConfig,
    LoggingConfig,
    MySQLConfig,
    Settings,
)

pytestmark = pytest.mark.unit


def test_default_logging_configuration() -> None:
    config = LoggingConfig()

    assert config.format == "console"
    assert config.console_enabled
    assert not config.file_enabled
    assert config.backup_count == 5


@pytest.mark.parametrize(
    "max_bytes",
    [0, -1, 100, 1023],
)
def test_invalid_file_size(
    max_bytes: int,
) -> None:
    with pytest.raises(ValidationError):
        LoggingConfig(max_bytes=max_bytes)


@pytest.mark.parametrize(
    "backup_count",
    [0, -1, 101],
)
def test_invalid_backup_count(
    backup_count: int,
) -> None:
    with pytest.raises(ValidationError):
        LoggingConfig(backup_count=backup_count)


def test_at_least_one_handler_required() -> None:
    with pytest.raises(ValidationError):
        LoggingConfig(
            console_enabled=False,
            file_enabled=False,
        )


def test_file_only_logging() -> None:
    config = LoggingConfig(
        console_enabled=False,
        file_enabled=True,
    )

    assert config.file_enabled
    assert not config.console_enabled


def test_invalid_log_format() -> None:
    with pytest.raises(ValidationError):
        LoggingConfig.model_validate({"format": "xml"})


def test_production_requires_json() -> None:
    with pytest.raises(
        ValidationError,
        match="Production logging must use JSON",
    ):
        Settings(
            application=ApplicationConfig(environment="production"),
            mysql=MySQLConfig(ssl_enabled=True),
            kafka=KafkaConfig(security_protocol="SASL_SSL"),
            logging=LoggingConfig(format="console"),
        )


def test_valid_production_json_logging() -> None:
    settings = Settings(
        application=ApplicationConfig(environment="production"),
        mysql=MySQLConfig(ssl_enabled=True),
        kafka=KafkaConfig(security_protocol="SASL_SSL"),
        logging=LoggingConfig(format="json"),
    )

    assert settings.logging.format == "json"
