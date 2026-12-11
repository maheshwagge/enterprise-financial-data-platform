"""Validate the project environment and package metadata."""

import sys
import tomllib
from importlib.metadata import version
from pathlib import Path

import pytest

from efdeip import __version__

pytestmark = pytest.mark.unit


def test_python_runtime_version() -> None:
    """Verify the project runs under Python 3.13."""

    assert sys.version_info[:2] == (3, 13)


def test_virtual_environment_is_active() -> None:
    """Verify tests run inside a virtual environment."""

    assert sys.prefix != sys.base_prefix


def test_installed_package_version() -> None:
    """Verify package metadata matches application version."""

    assert version("efdeip") == __version__


def test_project_python_requirement(
    project_root: Path,
) -> None:
    """Verify the declared Python compatibility range."""

    config_file = project_root / "pyproject.toml"

    with config_file.open("rb") as file:
        config = tomllib.load(file)

    assert config["project"]["requires-python"] == ">=3.13,<3.14"


def test_project_version_matches_metadata(
    project_root: Path,
) -> None:
    """Verify consistent version declarations."""

    config_file = project_root / "pyproject.toml"

    with config_file.open("rb") as file:
        config = tomllib.load(file)

    assert config["project"]["version"] == __version__


@pytest.mark.parametrize(
    "filename",
    [
        "requirements.txt",
        "requirements-dev.txt",
    ],
)
def test_dependency_lock_exists(
    project_root: Path,
    filename: str,
) -> None:
    """Verify dependency lock files exist and are not empty."""

    lock_file = project_root / filename

    assert lock_file.is_file(), f"Dependency lock file not found: {lock_file}"

    assert lock_file.stat().st_size > 0, f"Dependency lock file is empty: {lock_file}"
