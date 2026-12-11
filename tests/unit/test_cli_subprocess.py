"""Smoke tests for the installed CLI entry point."""

import json
import subprocess
import sys

import pytest

pytestmark = pytest.mark.unit


def test_installed_module_version() -> None:
    """Verify the installed package can be executed."""

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "efdeip",
            "--version",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )

    assert result.returncode == 0
    assert "efdeip 0.1.0" in result.stdout


def test_installed_module_health() -> None:
    """Verify the installed module reports runtime health."""

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "efdeip",
            "health",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )

    assert result.returncode == 0

    response = json.loads(result.stdout)

    assert response["status"] == "HEALTHY"


def test_installed_module_invalid_command() -> None:
    """Verify invalid CLI arguments return a nonzero exit code."""

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "efdeip",
            "invalid-command",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )

    assert result.returncode == 2
    assert "invalid choice" in result.stderr
