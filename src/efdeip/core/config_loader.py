"""Configuration file loading and merging utilities."""

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

from efdeip.core.exceptions import (
    ConfigurationFileNotFoundError,
    ConfigurationParseError,
)

ConfigData = dict[str, Any]


def load_yaml(path: Path) -> ConfigData:
    """Load a YAML file as a configuration dictionary."""

    if not path.is_file():
        raise ConfigurationFileNotFoundError(
            f"Configuration file not found: {path}"
        )

    try:
        with path.open("r", encoding="utf-8") as file:
            data: Any = yaml.safe_load(file)

    except (OSError, UnicodeError, yaml.YAMLError):
        raise ConfigurationParseError(
            f"Unable to parse configuration file: {path}"
        ) from None

    if data is None:
        return {}

    if not isinstance(data, dict):
        raise ConfigurationParseError(
            f"Configuration root must be a mapping: {path}"
        )

    if not all(isinstance(key, str) for key in data):
        raise ConfigurationParseError(
            f"Configuration keys must be strings: {path}"
        )

    return dict(data)


def deep_merge(
    base: ConfigData,
    override: ConfigData,
) -> ConfigData:
    """Recursively merge configuration dictionaries."""

    result = deepcopy(base)

    for key, value in override.items():
        existing_value = result.get(key)

        if isinstance(existing_value, dict) and isinstance(value, dict):
            result[key] = deep_merge(existing_value, value)
        else:
            result[key] = deepcopy(value)

    return result