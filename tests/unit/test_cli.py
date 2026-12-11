"""Unit tests for the EFDEIP command-line interface."""

import json
from datetime import datetime
from unittest.mock import patch

import pytest

from efdeip import __version__
from efdeip.cli import (
    build_parser,
    get_platform_info,
    get_runtime_health,
    main,
)

pytestmark = pytest.mark.unit


def test_platform_information() -> None:
    """Verify application metadata."""

    result = get_platform_info()

    assert result["application"] == "EFDEIP"
    assert result["version"] == __version__
    assert result["python_version"]
    assert result["operating_system"]
    assert result["architecture"]


def test_platform_timestamp_is_timezone_aware() -> None:
    """Verify timestamp includes timezone information."""

    result = get_platform_info()

    timestamp = datetime.fromisoformat(result["timestamp"])

    assert timestamp.tzinfo is not None
    assert timestamp.utcoffset() is not None


def test_supported_python_runtime(
    supported_python_version: tuple[int, int, int],
) -> None:
    """Verify Python 3.12 is supported."""

    with patch(
        "efdeip.cli.sys.version_info",
        supported_python_version,
    ):
        result = get_runtime_health()

    assert result["status"] == "HEALTHY"
    assert result["checks"]["python_runtime"]["status"] == "PASS"


@pytest.mark.parametrize(
    "python_version",
    [
        (3, 10, 0),
        (3, 11, 0),
        (3, 12, 0),
        (3, 14, 0),
    ],
)
def test_unsupported_python_runtime(
    python_version: tuple[int, int, int],
) -> None:
    """Verify unsupported Python versions are rejected."""

    with patch(
        "efdeip.cli.sys.version_info",
        python_version,
    ):
        result = get_runtime_health()

    assert result["status"] == "UNHEALTHY"
    assert result["checks"]["python_runtime"]["status"] == "FAIL"


def test_expected_python_version() -> None:
    """Verify the expected version matches the project baseline."""

    result = get_runtime_health()

    assert result["checks"]["python_runtime"]["expected"] == "3.13.x"


def test_external_services_not_checked() -> None:
    """Verify infrastructure health is not falsely reported."""

    result = get_runtime_health()

    checks = result["checks"]

    assert checks["mysql"]["status"] == "NOT_CHECKED"
    assert checks["kafka"]["status"] == "NOT_CHECKED"
    assert checks["object_storage"]["status"] == "NOT_CHECKED"


def test_info_command(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify info command returns valid JSON."""

    exit_code = main(["info"])

    captured = capsys.readouterr()

    result = json.loads(captured.out)

    assert exit_code == 0
    assert result["application"] == "EFDEIP"


def test_health_command_success(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify successful health command exit code."""

    with patch(
        "efdeip.cli.sys.version_info",
        (3, 13, 0),
    ):
        exit_code = main(["health"])

    captured = capsys.readouterr()

    result = json.loads(captured.out)

    assert exit_code == 0
    assert result["status"] == "HEALTHY"


def test_health_command_failure(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify unsuccessful health command exit code."""

    with patch(
        "efdeip.cli.sys.version_info",
        (3, 14, 0),
    ):
        exit_code = main(["health"])

    captured = capsys.readouterr()

    result = json.loads(captured.out)

    assert exit_code == 1
    assert result["status"] == "UNHEALTHY"


def test_invalid_command() -> None:
    """Verify invalid commands are rejected."""

    parser = build_parser()

    with pytest.raises(SystemExit) as error:
        parser.parse_args(["invalid"])

    assert error.value.code == 2


def test_missing_command() -> None:
    """Verify a command must be supplied."""

    with pytest.raises(SystemExit) as error:
        main([])

    assert error.value.code == 2


def test_version_command(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify the application version command."""

    with pytest.raises(SystemExit) as error:
        main(["--version"])

    captured = capsys.readouterr()

    assert error.value.code == 0
    assert f"efdeip {__version__}" in captured.out


def test_help_command(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify CLI help information."""

    with pytest.raises(SystemExit) as error:
        main(["--help"])

    captured = capsys.readouterr()

    assert error.value.code == 0
    assert "info" in captured.out
    assert "health" in captured.out
