"""Shared pytest fixtures for EFDEIP."""

from pathlib import Path

import pytest


@pytest.fixture
def project_root() -> Path:
    """Return the repository root directory."""

    return Path(__file__).resolve().parents[1]


@pytest.fixture
def supported_python_version() -> tuple[int, int, int]:
    """Return a supported Python runtime version."""

    return (3, 13, 0)
