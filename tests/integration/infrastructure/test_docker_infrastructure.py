"""EFDEIP infrastructure integration tests."""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from urllib.request import urlopen

import pytest
from dotenv import dotenv_values

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("EFDEIP_RUN_INFRA_TESTS") != "1",
        reason="Infrastructure tests are opt-in.",
    ),
]

PROJECT_ROOT = Path(__file__).resolve().parents[3]

ENVIRONMENT = dotenv_values(
    PROJECT_ROOT / ".env",
    interpolate=False,
)

COMPOSE_COMMAND = [
    "docker",
    "compose",
    "--project-name",
    "efdeip",
    "--env-file",
    str(PROJECT_ROOT / ".env"),
    "--file",
    str(
        PROJECT_ROOT
        / "infrastructure/docker/compose.yaml"
    ),
]

def get_port(setting: str, default_port: int) -> int:
    """Resolve and validate an infrastructure host port."""

    value = os.getenv(setting)

    if value is None:
        value = dotenv_values(
            PROJECT_ROOT / ".env",
            interpolate=False,
        ).get(setting)

    if value is None or not value.strip():
        return default_port

    try:
        port = int(value)
    except ValueError as exc:
        raise ValueError(
            f"Invalid port configuration for {setting}: {value}"
        ) from exc

    if not 1 <= port <= 65535:
        raise ValueError(
            f"Port for {setting} must be between 1 and 65535"
        )

    return port

@pytest.mark.parametrize(
    ("setting", "default_port"),
    [
        ("MYSQL_PORT", 3309),
        ("KAFKA_HOST_PORT", 19092),
        ("SCHEMA_REGISTRY_PORT", 8081),
        ("S3_HOST_PORT", 9000),
    ],
)
def test_host_port(
    setting: str,
    default_port: int,
) -> None:
    """Verify host TCP connectivity."""

    port = get_port(setting, default_port)

    with socket.create_connection(
        ("127.0.0.1", port),
        timeout=5,
    ):
        pass

@pytest.mark.parametrize(
    "service",
    [
        "mysql",
        "kafka",
        "schema-registry",
    ],
)
def test_container_health(service: str) -> None:
    """Verify configured container health."""

    result = subprocess.run(
        [*COMPOSE_COMMAND, "ps", "-q", service],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )

    container_id = result.stdout.strip()

    assert container_id

    health = subprocess.run(
        [
            "docker",
            "inspect",
            "--format",
            "{{.State.Health.Status}}",
            container_id,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )

    assert health.stdout.strip() == "healthy"

def test_seaweedfs_running() -> None:
    """Verify the storage container is running."""

    result = subprocess.run(
        [
            *COMPOSE_COMMAND,
            "ps",
            "--status",
            "running",
            "-q",
            "seaweedfs",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )

    assert result.stdout.strip()

def test_mysql_authenticated_query() -> None:
    """Verify MySQL application credentials."""

    command = (
        'MYSQL_PWD="$MYSQL_PASSWORD" '
        'mysql -h 127.0.0.1 '
        '-u "$MYSQL_USER" '
        '"$MYSQL_DATABASE" '
        '-N -e "SELECT 1"'
    )

    result = subprocess.run(
        [
            *COMPOSE_COMMAND,
            "exec",
            "-T",
            "mysql",
            "sh",
            "-ec",
            command,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )

    assert result.stdout.strip() == "1"

def test_kafka_metadata() -> None:
    """Verify Kafka metadata connectivity."""

    result = subprocess.run(
        [
            *COMPOSE_COMMAND,
            "exec",
            "-T",
            "kafka",
            "/opt/kafka/bin/kafka-topics.sh",
            "--bootstrap-server",
            "kafka:9092",
            "--list",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=25,
    )

    assert result.returncode == 0

def test_schema_registry() -> None:
    """Verify Schema Registry REST connectivity."""

    port = get_port("SCHEMA_REGISTRY_PORT", 8081)

    url = f"http://127.0.0.1:{port}/subjects"

    with urlopen(url, timeout=5) as response:
        assert response.status == 200

        subjects = json.load(response)

    assert isinstance(subjects, list)

@pytest.mark.timeout(180)
def test_storage_access_and_security() -> None:
    """Verify authenticated S3 operations."""

    result = subprocess.run(
        [
            sys.executable,
            str(
                PROJECT_ROOT
                / "scripts/infrastructure/storage_bootstrap.py"
            ),
            "--check-only",
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=160,
    )

    assert "[PASS] Application read/write" in result.stdout

    assert "[PASS] Invalid credentials rejected" in result.stdout

    assert (
        "[PASS] Unauthorized bucket creation rejected"
        in result.stdout
    )