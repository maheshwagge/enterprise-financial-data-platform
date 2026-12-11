"""Unit tests for YAML loading and configuration merging."""

from pathlib import Path

import pytest

from efdeip.core.config_loader import deep_merge, load_yaml
from efdeip.core.exceptions import (
    ConfigurationFileNotFoundError,
    ConfigurationParseError,
)

pytestmark = pytest.mark.unit


def test_load_valid_yaml(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"

    path.write_text(
        "mysql:\n  port: 3307\n",
        encoding="utf-8",
    )

    assert load_yaml(path) == {
        "mysql": {"port": 3307}
    }


def test_load_empty_yaml(tmp_path: Path) -> None:
    path = tmp_path / "empty.yaml"
    path.write_text("", encoding="utf-8")

    assert load_yaml(path) == {}


def test_missing_yaml_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationFileNotFoundError):
        load_yaml(tmp_path / "missing.yaml")


def test_invalid_yaml(tmp_path: Path) -> None:
    path = tmp_path / "invalid.yaml"
    path.write_text("mysql: [", encoding="utf-8")

    with pytest.raises(ConfigurationParseError):
        load_yaml(path)


def test_invalid_yaml_root(tmp_path: Path) -> None:
    path = tmp_path / "list.yaml"
    path.write_text("- one\n- two\n", encoding="utf-8")

    with pytest.raises(ConfigurationParseError):
        load_yaml(path)


def test_non_string_yaml_keys(tmp_path: Path) -> None:
    path = tmp_path / "keys.yaml"
    path.write_text("123: value\n", encoding="utf-8")

    with pytest.raises(ConfigurationParseError):
        load_yaml(path)


def test_deep_merge_nested_values() -> None:
    base = {
        "mysql": {
            "host": "localhost",
            "port": 3306,
        }
    }

    override = {
        "mysql": {
            "port": 3307,
        }
    }

    assert deep_merge(base, override) == {
        "mysql": {
            "host": "localhost",
            "port": 3307,
        }
    }


def test_deep_merge_does_not_mutate_inputs() -> None:
    base = {"mysql": {"port": 3306}}
    override = {"mysql": {"port": 3307}}

    deep_merge(base, override)

    assert base["mysql"]["port"] == 3306
    assert override["mysql"]["port"] == 3307


def test_deep_merge_adds_new_keys() -> None:
    assert deep_merge(
        {"first": 1},
        {"second": 2},
    ) == {
        "first": 1,
        "second": 2,
    }


def test_deep_merge_replaces_lists() -> None:
    assert deep_merge(
        {"columns": ["id", "name"]},
        {"columns": ["id"]},
    ) == {
        "columns": ["id"],
    }


def test_deep_merge_replaces_scalar() -> None:
    assert deep_merge(
        {"port": 3306},
        {"port": 3307},
    ) == {"port": 3307}


def test_deep_merge_supports_null_override() -> None:
    assert deep_merge(
        {"endpoint": "localhost"},
        {"endpoint": None},
    ) == {"endpoint": None}