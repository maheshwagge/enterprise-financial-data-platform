"""Command-line interface for the EFDEIP platform."""

import argparse
import json
import platform
import sys
from datetime import UTC, datetime

from efdeip import __version__


def get_platform_info() -> dict[str, object]:
    """Return application and runtime information."""

    return {
        "application": "EFDEIP",
        "version": __version__,
        "description": (
            "Enterprise Financial Data Engineering "
            "and Intelligence Platform"
        ),
        "python_version": platform.python_version(),
        "operating_system": platform.system(),
        "architecture": platform.machine(),
        "timestamp": datetime.now(UTC).isoformat(),
    }


def get_runtime_health() -> dict[str, object]:
    """Check the supported Python runtime.

    External service connectivity is not checked
    in the initial application version.
    """

    python_supported = sys.version_info[:2] == (3, 13)

    return {
        "status": "HEALTHY" if python_supported else "UNHEALTHY",
        "checks": {
            "python_runtime": {
                "status": "PASS" if python_supported else "FAIL",
                "expected": "3.13.X",
                "actual": platform.python_version(),
            },
            "mysql": {
                "status": "NOT_CHECKED",
            },
            "kafka": {
                "status": "NOT_CHECKED",
            },
            "object_storage": {
                "status": "NOT_CHECKED",
            },
        },
        "timestamp": datetime.now(UTC).isoformat(),
    }


def build_parser() -> argparse.ArgumentParser:
    """Create and configure the CLI argument parser."""

    parser = argparse.ArgumentParser(
        prog="efdeip",
        description=(
            "Enterprise Financial Data Engineering "
            "and Intelligence Platform"
        ),
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    subparsers.add_parser(
        "info",
        help="Display application information",
    )

    subparsers.add_parser(
        "health",
        help="Check Python runtime health",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Execute a platform command and return an exit code."""

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "info":
        print(json.dumps(get_platform_info(), indent=2))
        return 0

    if args.command == "health":
        result = get_runtime_health()

        print(json.dumps(result, indent=2))

        return 0 if result["status"] == "HEALTHY" else 1

    return 2