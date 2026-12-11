"""Unit tests for logging security processors."""

import json
from typing import Any

import pytest
from pydantic import SecretBytes, SecretStr

from efdeip.core.logging_processors import (
    REDACTED,
    is_sensitive_key,
    normalize_key,
    redact_sensitive_data,
    redact_text,
    redact_value,
    sanitize_exception,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "key",
    [
        "password",
        "PASSWORD",
        "mysql_password",
        "apiKey",
        "api-key",
        "accessToken",
        "authorization",
        "private_key",
        "customer_name",
        "email",
        "account_number",
        "card_number",
        "cvv",
        "pin",
        "annual_income",
        "payload",
    ],
)
def test_sensitive_key_detection(
    key: str,
) -> None:
    assert is_sensitive_key(key)


@pytest.mark.parametrize(
    "key",
    [
        "records_read",
        "duration_ms",
        "pipeline_run_id",
        "correlation_id",
        "batch_id",
        "status",
    ],
)
def test_safe_key_detection(
    key: str,
) -> None:
    assert not is_sensitive_key(key)


def test_normalize_camel_case() -> None:
    assert normalize_key("accessToken") == ("access_token")


def test_top_level_redaction() -> None:
    event = {
        "event": "connection",
        "password": "synthetic-password",
        "records_read": 100,
    }

    result = redact_sensitive_data(
        None,
        "info",
        event,
    )

    assert result["password"] == REDACTED
    assert result["records_read"] == 100


def test_nested_dictionary_redaction() -> None:
    value = {
        "connection": {
            "password": "synthetic-password",
            "port": 3307,
        }
    }

    result = redact_value(value)

    assert result["connection"]["password"] == REDACTED
    assert result["connection"]["port"] == 3307


def test_nested_list_redaction() -> None:
    value = [
        {
            "email": "test@example.com",
            "status": "active",
        }
    ]

    result = redact_value(value)

    assert result[0]["email"] == REDACTED
    assert result[0]["status"] == "active"


def test_secret_string_redaction() -> None:
    assert redact_value(SecretStr("synthetic-secret")) == REDACTED


def test_secret_bytes_redaction() -> None:
    assert redact_value(SecretBytes(b"synthetic-secret")) == REDACTED


def test_email_text_redaction() -> None:
    result = redact_text("Customer test@example.com processed")

    assert "test@example.com" not in result
    assert REDACTED in result


def test_bearer_token_redaction() -> None:
    result = redact_text("Authorization: Bearer synthetic.token")

    assert "synthetic.token" not in result


def test_password_text_redaction() -> None:
    result = redact_text("password=synthetic-password")

    assert "synthetic-password" not in result


def test_connection_url_redaction() -> None:
    result = redact_text("mysql://user:synthetic-password@localhost/db")

    assert "synthetic-password" not in result


def test_original_dictionary_not_modified() -> None:
    original = {"password": "synthetic-password"}

    redact_value(original)

    assert original["password"] == ("synthetic-password")


@pytest.mark.parametrize(
    "value",
    [None, True, False, 100, 12.5],
)
def test_safe_primitive_values(
    value: Any,
) -> None:
    assert redact_value(value) == value


def test_arbitrary_object_is_redacted() -> None:
    class UnsafeObject:
        def __repr__(self) -> str:
            return "synthetic-secret"

    assert redact_value(UnsafeObject()) == REDACTED


def test_recursive_structure_is_safe() -> None:
    value: dict[str, Any] = {}

    value["self"] = value

    result = redact_value(value)

    assert REDACTED in json.dumps(result)


def test_exception_message_is_suppressed() -> None:
    try:
        raise ValueError("password=synthetic-secret")

    except ValueError:
        result = sanitize_exception(
            None,
            "error",
            {"exc_info": True},
        )

    assert result["error_type"] == "ValueError"
    assert "synthetic-secret" not in str(result)


def test_exception_frames_are_optional() -> None:
    try:
        raise RuntimeError("Synthetic failure")

    except RuntimeError:
        result = sanitize_exception(
            None,
            "error",
            {"exc_info": True},
            include_frames=True,
        )

    assert result["exception_frames"]
    assert "file" in result["exception_frames"][0]
    assert "function" in result["exception_frames"][0]
    assert "line" in result["exception_frames"][0]


def test_no_active_exception() -> None:
    result = sanitize_exception(
        None,
        "error",
        {"exc_info": True},
    )

    assert "error_type" not in result


def test_exception_instance_supported() -> None:
    result = sanitize_exception(
        None,
        "error",
        {"exc_info": ValueError("Synthetic failure")},
    )

    assert result["error_type"] == "ValueError"


def test_untrusted_exception_string_removed() -> None:
    result = sanitize_exception(
        None,
        "error",
        {
            "exception": "synthetic-sensitive-data",
            "stack": "synthetic-stack",
        },
    )

    assert "exception" not in result
    assert "stack" not in result
