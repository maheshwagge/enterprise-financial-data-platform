"""Command-line interface for the EFDEIP platform."""

import argparse
import json
import platform
import sys
from datetime import UTC, datetime
from typing import Final, Literal, TypedDict
from pathlib import Path

from efdeip.core.config import get_settings
from efdeip.core.exceptions import ConfigurationError
from efdeip.core.pipeline_config import load_pipeline_config

from efdeip import __version__

SUPPORTED_PYTHON_VERSION: Final = (3, 13)


class PlatformInfo(TypedDict):
    """Application and runtime information."""

    application: str
    version: str
    description: str
    python_version: str
    operating_system: str
    architecture: str
    timestamp: str


class PythonRuntimeCheck(TypedDict):
    """Python runtime compatibility result."""

    status: Literal["PASS", "FAIL"]
    expected: str
    actual: str


class ExternalServiceCheck(TypedDict):
    """External service check result."""

    status: Literal["NOT_CHECKED"]


class HealthChecks(TypedDict):
    """Individual application health checks."""

    python_runtime: PythonRuntimeCheck
    mysql: ExternalServiceCheck
    kafka: ExternalServiceCheck
    object_storage: ExternalServiceCheck


class RuntimeHealth(TypedDict):
    """Overall runtime health response."""

    status: Literal["HEALTHY", "UNHEALTHY"]
    checks: HealthChecks
    timestamp: str


def get_platform_info() -> PlatformInfo:
    """Return application and runtime information."""

    return {
        "application": "EFDEIP",
        "version": __version__,
        "description": ("Enterprise Financial Data Engineering and Intelligence Platform"),
        "python_version": platform.python_version(),
        "operating_system": platform.system(),
        "architecture": platform.machine(),
        "timestamp": datetime.now(UTC).isoformat(),
    }


def get_runtime_health() -> RuntimeHealth:
    """Validate the supported Python runtime.

    External services are not checked in this module.
    """

    python_supported = sys.version_info[:2] == SUPPORTED_PYTHON_VERSION

    expected_version = f"{SUPPORTED_PYTHON_VERSION[0]}.{SUPPORTED_PYTHON_VERSION[1]}.x"

    return {
        "status": "HEALTHY" if python_supported else "UNHEALTHY",
        "checks": {
            "python_runtime": {
                "status": "PASS" if python_supported else "FAIL",
                "expected": expected_version,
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
        description=("Enterprise Financial Data Engineering and Intelligence Platform"),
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

    config_parser = subparsers.add_parser(
        "config",
        help="Validate application configuration",
    )

    config_parser.add_argument(
        "--config-dir",
        type=Path,
        default=Path("configs"),
    )

    config_parser.add_argument(
        "--env",
        choices=["development", "staging", "production"],
        default=None,
    )

    pipeline_parser = subparsers.add_parser(
        "pipeline-config",
        help="Validate pipeline configuration",
    )

    pipeline_parser.add_argument(
        "--file",
        type=Path,
        required=True,
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Execute a platform command."""

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "info":
        print(json.dumps(get_platform_info(), indent=2))
        return 0

    if args.command == "health":
        result = get_runtime_health()

        print(json.dumps(result, indent=2))

        return 0 if result["status"] == "HEALTHY" else 1

    if args.command == "config":
        try:
            settings = get_settings(
                config_dir=args.config_dir.resolve(),
                environment=args.env,
            )

            print(
                json.dumps(
                    {
                        "status": "VALID",
                        "environment": settings.application.environment,
                        "application": settings.application.name,
                        "log_level": settings.application.log_level,
                        "mysql_port": settings.mysql.port,
                        "kafka_security": settings.kafka.security_protocol,
                        "snowflake_database": settings.snowflake.database,
                    },
                    indent=2,
                )
            )

            return 0

        except ConfigurationError as error:
            print(
                json.dumps(
                    {
                        "status": "INVALID",
                        "error": str(error),
                    },
                    indent=2,
                ),
                file=sys.stderr,
            )

            return 1

    if args.command == "pipeline-config":
        try:
            pipeline = load_pipeline_config(args.file)

            print(
                json.dumps(
                    {
                        "status": "VALID",
                        "pipeline_name": pipeline.pipeline_name,
                        "source_type": pipeline.source.type,
                        "strategy": pipeline.extraction.strategy,
                        "batch_size": pipeline.extraction.batch_size,
                        "destination": pipeline.destination.layer,
                    },
                    indent=2,
                )
            )

            return 0

        except ConfigurationError as error:
            print(
                json.dumps(
                    {
                        "status": "INVALID",
                        "error": str(error),
                    },
                    indent=2,
                ),
                file=sys.stderr,
            )

            return 1

    return 2
