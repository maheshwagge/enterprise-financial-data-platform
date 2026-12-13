"""Secure database URL tests."""

from typing import Any

import pytest
from pydantic import SecretStr

from efdeip.database.exceptions import (
    DatabaseConfigurationError,
)
from efdeip.database.url_builder import build_mysql_url

pytestmark = pytest.mark.unit


def valid_parameters() -> dict[str, Any]:
    return {
        "host": "127.0.0.1",
        "port": 3309,
        "database": "efdeip_control",
        "username": "efdeip_app",
        "password": SecretStr("test-password"),
    }


def test_mysql_url() -> None:
    url = build_mysql_url(**valid_parameters())

    assert url.drivername == "mysql+pymysql"
    assert url.host == "127.0.0.1"
    assert url.port == 3309
    assert url.database == "efdeip_control"


def test_password_masking() -> None:
    url = build_mysql_url(**valid_parameters())

    assert "test-password" not in str(url)
    assert "***" in str(url)


def test_special_characters() -> None:
    parameters = valid_parameters()
    parameters["password"] = SecretStr("p@ss:#/?%")

    url = build_mysql_url(**parameters)

    assert url.password == "p@ss:#/?%"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("host", ""),
        ("host", "   "),
        ("port", 0),
        ("port", -1),
        ("port", 65536),
        ("port", 99999),
        ("database", ""),
        ("username", ""),
        ("password", SecretStr("")),
    ],
)
def test_invalid_configuration(
    field: str,
    value: Any,
) -> None:
    parameters = valid_parameters()
    parameters[field] = value

    with pytest.raises(DatabaseConfigurationError):
        build_mysql_url(**parameters)
