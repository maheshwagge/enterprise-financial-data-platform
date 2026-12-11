"""Central application configuration management."""

import os
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Final

from dotenv import dotenv_values
from pydantic import ValidationError

from efdeip.core.config_loader import (
    ConfigData,
    deep_merge,
    load_yaml,
)
from efdeip.core.config_models import Settings
from efdeip.core.exceptions import (
    ConfigurationValidationError,
    UnsupportedEnvironmentError,
)

SUPPORTED_ENVIRONMENTS: Final = frozenset({"development", "staging", "production"})

ENVIRONMENT_MAPPING: Final[dict[str, tuple[str, str]]] = {
    "APP_NAME": ("application", "name"),
    "APP_VERSION": ("application", "version"),
    "APP_TIMEZONE": ("application", "timezone"),
    "APP_DEBUG": ("application", "debug"),
    "LOG_LEVEL": ("application", "log_level"),
    "LOG_FORMAT": ("logging", "format"),
    "LOG_CONSOLE_ENABLED": ("logging", "console_enabled"),
    "LOG_FILE_ENABLED": ("logging", "file_enabled"),
    "LOG_FILE_PATH": ("logging", "file_path"),
    "LOG_MAX_BYTES": ("logging", "max_bytes"),
    "LOG_BACKUP_COUNT": ("logging", "backup_count"),
    "LOG_INCLUDE_EXCEPTION_FRAMES": (
        "logging",
        "include_exception_frames",
    ),
    "MYSQL_HOST": ("mysql", "host"),
    "MYSQL_PORT": ("mysql", "port"),
    "MYSQL_DATABASE": ("mysql", "database"),
    "MYSQL_USER": ("mysql", "user"),
    "MYSQL_PASSWORD": ("mysql", "password"),
    "MYSQL_POOL_SIZE": ("mysql", "pool_size"),
    "MYSQL_MAX_OVERFLOW": ("mysql", "max_overflow"),
    "MYSQL_SSL_ENABLED": ("mysql", "ssl_enabled"),
    "KAFKA_BOOTSTRAP_SERVERS": ("kafka", "bootstrap_servers"),
    "KAFKA_CLIENT_ID": ("kafka", "client_id"),
    "KAFKA_CONSUMER_GROUP": ("kafka", "consumer_group"),
    "KAFKA_SECURITY_PROTOCOL": ("kafka", "security_protocol"),
    "SCHEMA_REGISTRY_URL": ("kafka", "schema_registry_url"),
    "S3_ENDPOINT_URL": ("object_storage", "endpoint_url"),
    "S3_REGION": ("object_storage", "region"),
    "S3_ACCESS_KEY": ("object_storage", "access_key"),
    "S3_SECRET_KEY": ("object_storage", "secret_key"),
    "S3_BRONZE_BUCKET": ("object_storage", "bronze_bucket"),
    "S3_SILVER_BUCKET": ("object_storage", "silver_bucket"),
    "S3_GOLD_BUCKET": ("object_storage", "gold_bucket"),
    "S3_SYSTEM_BUCKET": ("object_storage", "system_bucket"),
    "S3_USE_SSL": ("object_storage", "use_ssl"),
    "SNOWFLAKE_ACCOUNT": ("snowflake", "account"),
    "SNOWFLAKE_USER": ("snowflake", "user"),
    "SNOWFLAKE_ROLE": ("snowflake", "role"),
    "SNOWFLAKE_WAREHOUSE": ("snowflake", "warehouse"),
    "SNOWFLAKE_DATABASE": ("snowflake", "database"),
    "SNOWFLAKE_SCHEMA": ("snowflake", "schema_name"),
    "SNOWFLAKE_PRIVATE_KEY_PATH": ("snowflake", "private_key_path"),
}

NULLABLE_ENVIRONMENT_KEYS: Final = frozenset(
    {
        "S3_ENDPOINT_URL",
        "SCHEMA_REGISTRY_URL",
    }
)


def environment_to_config(
    values: Mapping[str, str | None],
) -> ConfigData:
    """Convert supported environment variables into nested settings."""

    result: ConfigData = {}

    for variable, (section, field) in ENVIRONMENT_MAPPING.items():
        value = values.get(variable)

        if value is None:
            continue

        if value == "" and variable in NULLABLE_ENVIRONMENT_KEYS:
            result.setdefault(section, {})[field] = None
        else:
            result.setdefault(section, {})[field] = value

    return result


def load_settings(
    config_dir: Path,
    environment: str | None = None,
    dotenv_path: Path | None = None,
    overrides: ConfigData | None = None,
) -> Settings:
    """Load and validate application configuration."""

    selected_environment = environment or os.environ.get("APP_ENV") or "development"

    if selected_environment not in SUPPORTED_ENVIRONMENTS:
        raise UnsupportedEnvironmentError("Unsupported application environment.")

    base_config = load_yaml(config_dir / "base.yaml")

    environment_config = load_yaml(config_dir / "environments" / f"{selected_environment}.yaml")

    merged = deep_merge(base_config, environment_config)

    if selected_environment == "development":
        local_env_file = dotenv_path or config_dir.parent / ".env"

        if local_env_file.is_file():
            dotenv_config = environment_to_config(dotenv_values(local_env_file, interpolate=False))

            merged = deep_merge(merged, dotenv_config)

    merged = deep_merge(
        merged,
        environment_to_config(os.environ),
    )

    if overrides is not None:
        merged = deep_merge(merged, overrides)

    merged = deep_merge(
        merged,
        {
            "application": {
                "environment": selected_environment,
            }
        },
    )

    try:
        return Settings.model_validate(merged)

    except ValidationError as error:
        locations = [
            ".".join(str(part) for part in item["loc"]) or "settings"
            for item in error.errors(
                include_url=False,
                include_context=False,
                include_input=False,
            )
        ]

        raise ConfigurationValidationError(
            "Invalid configuration fields: " + ", ".join(locations)
        ) from None


@lru_cache(maxsize=8)
def get_settings(
    config_dir: Path,
    environment: str | None = None,
) -> Settings:
    """Return cached immutable application configuration."""

    return load_settings(
        config_dir=config_dir,
        environment=environment,
    )


def clear_settings_cache() -> None:
    """Clear cached settings for testing or controlled reloads."""

    get_settings.cache_clear()
