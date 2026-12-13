"""Unit tests for central configuration management."""

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from efdeip.core.config import (
    ENVIRONMENT_MAPPING,
    clear_settings_cache,
    environment_to_config,
    get_settings,
    load_settings,
)
from efdeip.core.exceptions import (
    ConfigurationValidationError,
    UnsupportedEnvironmentError,
)

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """Prevent workstation environment variables affecting tests."""

    for key in ENVIRONMENT_MAPPING:
        monkeypatch.delenv(key, raising=False)

    monkeypatch.delenv("APP_ENV", raising=False)

    clear_settings_cache()

    yield

    clear_settings_cache()


@pytest.fixture
def config_dir(
    tmp_path: Path,
    project_root: Path,
) -> Path:
    destination = tmp_path / "configs"

    shutil.copytree(
        project_root / "configs",
        destination,
    )

    return destination


def test_default_environment(config_dir: Path) -> None:
    settings = load_settings(config_dir)

    assert settings.application.environment == "development"


def test_development_mysql_port(config_dir: Path) -> None:
    settings = load_settings(config_dir, "development")

    assert settings.mysql.port == 3309


def test_staging_environment(config_dir: Path) -> None:
    settings = load_settings(config_dir, "staging")

    assert settings.application.environment == "staging"
    assert settings.mysql.ssl_enabled


def test_production_environment(config_dir: Path) -> None:
    settings = load_settings(config_dir, "production")

    assert settings.application.environment == "production"
    assert not settings.application.debug
    assert settings.logging.format == "json"


def test_unsupported_environment(config_dir: Path) -> None:
    with pytest.raises(UnsupportedEnvironmentError):
        load_settings(config_dir, "invalid")


def test_environment_selection(
    config_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "staging")

    settings = load_settings(config_dir)

    assert settings.application.environment == "staging"


def test_explicit_environment_has_priority(
    config_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "staging")

    settings = load_settings(config_dir, "development")

    assert settings.application.environment == "development"


def test_dotenv_override(config_dir: Path) -> None:
    dotenv_path = config_dir.parent / ".env"

    dotenv_path.write_text(
        "MYSQL_PORT=3308\n",
        encoding="utf-8",
    )

    settings = load_settings(config_dir)

    assert settings.mysql.port == 3308


def test_os_environment_overrides_dotenv(
    config_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dotenv_path = config_dir.parent / ".env"

    dotenv_path.write_text(
        "MYSQL_PORT=3308\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("MYSQL_PORT", "3309")

    settings = load_settings(config_dir)

    assert settings.mysql.port == 3309


def test_runtime_override_has_priority(
    config_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MYSQL_PORT", "3309")

    settings = load_settings(
        config_dir,
        overrides={"mysql": {"port": 3310}},
    )

    assert settings.mysql.port == 3310


def test_production_ignores_dotenv(
    config_dir: Path,
) -> None:
    dotenv_path = config_dir.parent / ".env"

    dotenv_path.write_text(
        "MYSQL_PORT=9999\nAPP_DEBUG=true\n",
        encoding="utf-8",
    )

    settings = load_settings(config_dir, "production")

    assert settings.mysql.port == 3306
    assert not settings.application.debug


def test_invalid_environment_override(
    config_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MYSQL_PORT", "invalid")

    with pytest.raises(ConfigurationValidationError):
        load_settings(config_dir)


def test_validation_error_does_not_expose_input(
    config_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "MYSQL_PORT",
        "synthetic-sensitive-value",
    )

    with pytest.raises(ConfigurationValidationError) as error:
        load_settings(config_dir)

    assert "synthetic-sensitive-value" not in str(error.value)


def test_settings_cache(config_dir: Path) -> None:
    first = get_settings(config_dir)
    second = get_settings(config_dir)

    assert first is second


def test_settings_cache_clear(config_dir: Path) -> None:
    first = get_settings(config_dir)

    clear_settings_cache()

    second = get_settings(config_dir)

    assert first is not second


def test_environment_mapping() -> None:
    result = environment_to_config(
        {
            "MYSQL_PORT": "3309",
            "LOG_LEVEL": "DEBUG",
        }
    )

    assert result == {
        "mysql": {"port": "3309"},
        "application": {"log_level": "DEBUG"},
    }


def test_logging_environment_mapping() -> None:
    result = environment_to_config(
        {
            "LOG_FORMAT": "json",
            "LOG_CONSOLE_ENABLED": "false",
            "LOG_FILE_ENABLED": "true",
            "LOG_FILE_PATH": "logs/custom.log",
            "LOG_MAX_BYTES": "2048",
            "LOG_BACKUP_COUNT": "3",
            "LOG_INCLUDE_EXCEPTION_FRAMES": "true",
        }
    )

    assert result == {
        "logging": {
            "format": "json",
            "console_enabled": "false",
            "file_enabled": "true",
            "file_path": "logs/custom.log",
            "max_bytes": "2048",
            "backup_count": "3",
            "include_exception_frames": "true",
        }
    }


def test_logging_environment_overrides_yaml(
    config_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LOG_FORMAT", "json")
    monkeypatch.setenv("LOG_FILE_ENABLED", "false")

    settings = load_settings(config_dir, "development")

    assert settings.logging.format == "json"
    assert not settings.logging.file_enabled


def test_unknown_environment_variable_is_ignored() -> None:
    assert environment_to_config({"UNRELATED_VARIABLE": "value"}) == {}


def test_empty_endpoint_becomes_none() -> None:
    result = environment_to_config({"S3_ENDPOINT_URL": ""})

    assert result == {"object_storage": {"endpoint_url": None}}


def test_none_environment_value_is_ignored() -> None:
    assert environment_to_config({"MYSQL_HOST": None}) == {}


def test_development_logging_configuration(
    config_dir: Path,
) -> None:
    settings = load_settings(
        config_dir,
        "development",
    )

    assert settings.logging.format == "console"
    assert settings.logging.file_enabled


def test_production_logging_configuration(
    config_dir: Path,
) -> None:
    settings = load_settings(
        config_dir,
        "production",
    )

    assert settings.logging.format == "json"
    assert not settings.logging.file_enabled


def test_logging_environment_override(
    config_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "LOG_FORMAT",
        "json",
    )

    settings = load_settings(config_dir)

    assert settings.logging.format == "json"


def test_invalid_logging_environment_override(
    config_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "LOG_FORMAT",
        "invalid",
    )

    with pytest.raises(ConfigurationValidationError):
        load_settings(config_dir)
