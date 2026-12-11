"""Unit tests for typed configuration models."""

import pytest
from pydantic import ValidationError

from efdeip.core.config_models import (
    ApplicationConfig,
    KafkaConfig,
    LoggingConfig,
    MySQLConfig,
    ObjectStorageConfig,
    RetryConfig,
    Settings,
)
from efdeip.core.exceptions import MissingSecretError

pytestmark = pytest.mark.unit


def test_application_defaults() -> None:
    config = ApplicationConfig()

    assert config.name == "efdeip"
    assert config.environment == "development"
    assert config.timezone == "UTC"


def test_mysql_defaults() -> None:
    config = MySQLConfig()

    assert config.port == 3306
    assert config.pool_size == 5


@pytest.mark.parametrize("port", [0, -1, 65536, 70000])
def test_invalid_mysql_port(port: int) -> None:
    with pytest.raises(ValidationError):
        MySQLConfig(port=port)


@pytest.mark.parametrize("pool_size", [0, -1, 101])
def test_invalid_pool_size(pool_size: int) -> None:
    with pytest.raises(ValidationError):
        MySQLConfig(pool_size=pool_size)


def test_invalid_log_level() -> None:
    with pytest.raises(ValidationError):
        ApplicationConfig.model_validate({"log_level": "INVALID"})


def test_unknown_configuration_field() -> None:
    with pytest.raises(ValidationError):
        MySQLConfig.model_validate({"unknown_field": "value"})


def test_configuration_is_immutable() -> None:
    config = MySQLConfig()

    with pytest.raises(ValidationError):
        config.port = 3307


def test_mysql_secret_is_masked() -> None:
    config = MySQLConfig.model_validate({"password": "synthetic-test-secret"})

    assert "synthetic-test-secret" not in repr(config)
    assert "synthetic-test-secret" not in config.model_dump_json()


def test_mysql_password_required() -> None:
    with pytest.raises(MissingSecretError):
        MySQLConfig().require_password()


def test_mysql_password_available() -> None:
    config = MySQLConfig.model_validate({"password": "synthetic-test-secret"})

    assert config.require_password().get_secret_value() == ("synthetic-test-secret")


def test_incomplete_storage_credentials() -> None:
    with pytest.raises(ValidationError):
        ObjectStorageConfig.model_validate({"access_key": "synthetic-key"})


def test_complete_storage_credentials() -> None:
    config = ObjectStorageConfig.model_validate(
        {
            "access_key": "synthetic-key",
            "secret_key": "synthetic-secret",
        }
    )

    assert config.access_key.get_secret_value() == "synthetic-key"


def test_invalid_retry_delay() -> None:
    with pytest.raises(ValidationError):
        RetryConfig(
            initial_delay_seconds=10,
            max_delay_seconds=5,
        )


def test_production_rejects_insecure_mysql() -> None:
    with pytest.raises(ValidationError):
        Settings(
            application=ApplicationConfig(environment="production"),
            mysql=MySQLConfig(ssl_enabled=False),
        )


def test_production_rejects_debug_mode() -> None:
    with pytest.raises(ValidationError):
        Settings(
            application=ApplicationConfig(
                environment="production",
                debug=True,
            )
        )


def test_production_rejects_insecure_storage() -> None:
    with pytest.raises(ValidationError):
        Settings(
            application=ApplicationConfig(environment="production"),
            mysql=MySQLConfig(ssl_enabled=True),
            object_storage=ObjectStorageConfig(use_ssl=False),
        )


def test_production_rejects_insecure_kafka() -> None:
    with pytest.raises(ValidationError):
        Settings(
            application=ApplicationConfig(environment="production"),
            mysql=MySQLConfig(ssl_enabled=True),
            kafka=KafkaConfig(security_protocol="PLAINTEXT"),
        )


def test_production_rejects_non_json_logging() -> None:
    with pytest.raises(
        ValidationError,
        match=r"Production logging must use JSON format\.",
    ):
        Settings(
            application=ApplicationConfig(environment="production"),
            mysql=MySQLConfig(ssl_enabled=True),
            kafka=KafkaConfig(security_protocol="SASL_SSL"),
            object_storage=ObjectStorageConfig(use_ssl=True),
            logging=LoggingConfig(format="console"),
        )


def test_valid_production_configuration() -> None:
    settings = Settings(
        application=ApplicationConfig(environment="production"),
        mysql=MySQLConfig(ssl_enabled=True),
        kafka=KafkaConfig(security_protocol="SASL_SSL"),
        object_storage=ObjectStorageConfig(use_ssl=True),
        logging=LoggingConfig(format="json"),
    )

    assert settings.application.environment == "production"
