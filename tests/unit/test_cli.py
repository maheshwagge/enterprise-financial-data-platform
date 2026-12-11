"""Initial unit tests for the EFDEIP command-line interface."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from efdeip.cli import (
    build_parser,
    get_platform_info,
    get_runtime_health,
    main,
)

class TestCLI(unittest.TestCase):

    def test_platform_information(self) -> None:
        result = get_platform_info()

        self.assertEqual(result["application"], "EFDEIP")
        self.assertEqual(result["version"], "0.1.0")
        self.assertIn("python_version", result)
        self.assertIn("timestamp", result)

    def test_supported_python_runtime(self) -> None:
        with patch(
            "efdeip.cli.sys.version_info",
            (3, 12, 0),
        ):
            result = get_runtime_health()

        self.assertEqual(result["status"], "HEALTHY")
        self.assertEqual(
            result["checks"]["python_runtime"]["status"],
            "PASS",
        )

    def test_unsupported_python_runtime(self) -> None:
        with patch(
            "efdeip.cli.sys.version_info",
            (3, 13, 0),
        ):
            result = get_runtime_health()

        self.assertEqual(result["status"], "UNHEALTHY")

    def test_external_services_not_checked(self) -> None:
        result = get_runtime_health()

        for service in ("mysql", "kafka", "object_storage"):
            self.assertEqual(
                result["checks"][service]["status"],
                "NOT_CHECKED",
            )

    def test_info_command(self) -> None:
        output = io.StringIO()

        with redirect_stdout(output):
            exit_code = main(["info"])

        result = json.loads(output.getvalue())

        self.assertEqual(exit_code, 0)
        self.assertEqual(result["application"], "EFDEIP")

    def test_health_command_success(self) -> None:
        with patch(
            "efdeip.cli.sys.version_info",
            (3, 12, 0),
        ):
            with redirect_stdout(io.StringIO()):
                exit_code = main(["health"])

        self.assertEqual(exit_code, 0)

    def test_health_command_failure(self) -> None:
        with patch(
            "efdeip.cli.sys.version_info",
            (3, 13, 0),
        ):
            with redirect_stdout(io.StringIO()):
                exit_code = main(["health"])

        self.assertEqual(exit_code, 1)

    def test_invalid_command(self) -> None:
        parser = build_parser()

        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as context:
                parser.parse_args(["invalid"])

        self.assertEqual(context.exception.code, 2)

if __name__ == "__main__":
    unittest.main()