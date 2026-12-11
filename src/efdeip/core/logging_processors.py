"""Processors for safe structured logging."""

import re
import sys
from collections.abc import Mapping
from pathlib import Path
from types import TracebackType
from typing import Any, Final

from pydantic import SecretBytes, SecretStr
from structlog.typing import EventDict, WrappedLogger

REDACTED: Final = "[REDACTED]"
MAX_REDACTION_DEPTH: Final = 20

SENSITIVE_KEYS: Final = frozenset(
    {
        "password",
        "passwd",
        "pwd",
        "secret",
        "secret_key",
        "access_key",
        "access_token",
        "refresh_token",
        "session_token",
        "token",
        "api_key",
        "authorization",
        "credential",
        "credentials",
        "private_key",
        "client_secret",
        "card_number",
        "credit_card_number",
        "debit_card_number",
        "card_token",
        "cvv",
        "cvc",
        "pin",
        "account_number",
        "account_number_token",
        "email",
        "email_address",
        "phone",
        "phone_number",
        "mobile_number",
        "first_name",
        "last_name",
        "full_name",
        "customer_name",
        "date_of_birth",
        "dob",
        "address",
        "address_line",
        "aadhaar",
        "aadhaar_number",
        "pan",
        "pan_number",
        "ssn",
        "annual_income",
        "current_balance",
        "available_balance",
        "ip_address",
        "device_id",
        "payload",
        "raw_record",
        "raw_data",
        "request_body",
        "response_body",
        "connection_string",
        "database_url",
        "dsn",
        "cookie",
        "set_cookie",
    }
)

SENSITIVE_SUFFIXES: Final = (
    "_password",
    "_passwd",
    "_secret",
    "_secret_key",
    "_access_key",
    "_api_key",
    "_token",
    "_private_key",
    "_credential",
    "_credentials",
    "_connection_string",
)

EMAIL_PATTERN: Final = re.compile(
    r"\b[A-Za-z0-9._%+-]+"
    r"@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

BEARER_PATTERN: Final = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+")

CONNECTION_URL_PATTERN: Final = re.compile(
    r"\b[a-zA-Z][a-zA-Z0-9+.-]*://"
    r"[^/\s]+:[^@\s]+@[^\s]+"
)

CREDENTIAL_PATTERN: Final = re.compile(
    r"(?i)\b("
    r"password|passwd|pwd|secret|api[_-]?key|"
    r"access[_-]?token|refresh[_-]?token"
    r")\s*[:=]\s*"
    r"""(?:"[^"]*"|'[^']*'|[^\s,;]+)"""
)

CAMEL_CASE_PATTERN: Final = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def normalize_key(key: str) -> str:
    """Normalize common field naming conventions."""

    normalized = CAMEL_CASE_PATTERN.sub("_", key)

    return normalized.lower().replace("-", "_").replace(" ", "_")


def is_sensitive_key(key: str) -> bool:
    """Identify sensitive field names."""

    normalized = normalize_key(key)

    return normalized in SENSITIVE_KEYS or normalized.endswith(SENSITIVE_SUFFIXES)


def redact_text(value: str) -> str:
    """Redact recognizable sensitive patterns from text."""

    value = CONNECTION_URL_PATTERN.sub(
        REDACTED,
        value,
    )

    value = BEARER_PATTERN.sub(
        REDACTED,
        value,
    )

    value = EMAIL_PATTERN.sub(
        REDACTED,
        value,
    )

    return CREDENTIAL_PATTERN.sub(
        REDACTED,
        value,
    )


def redact_value(
    value: Any,
    depth: int = 0,
) -> Any:
    """Recursively redact sensitive values."""

    if depth >= MAX_REDACTION_DEPTH:
        return REDACTED

    if isinstance(value, (SecretStr, SecretBytes)):
        return REDACTED

    if isinstance(value, Mapping):
        result: dict[str, Any] = {}

        for key, item in value.items():
            normalized_key = key if isinstance(key, str) else "[NON_STRING_KEY]"

            safe_key = redact_text(normalized_key)

            if is_sensitive_key(normalized_key):
                result[safe_key] = REDACTED
            else:
                result[safe_key] = redact_value(
                    item,
                    depth + 1,
                )

        return result

    if isinstance(value, (list, tuple, set, frozenset)):
        return [redact_value(item, depth + 1) for item in value]

    if isinstance(value, str):
        return redact_text(value)

    if value is None or isinstance(value, (bool, int, float)):
        return value

    # Avoid calling arbitrary object repr() or str().
    return REDACTED


def redact_sensitive_data(
    logger: WrappedLogger,
    method_name: str,
    event_dict: EventDict,
) -> EventDict:
    """Redact sensitive fields before rendering logs."""

    result: EventDict = {}

    for key, value in event_dict.items():
        safe_key = redact_text(key)

        if is_sensitive_key(key):
            result[safe_key] = REDACTED
        else:
            result[safe_key] = redact_value(value)

    return result


def sanitize_exception(
    logger: WrappedLogger,
    method_name: str,
    event_dict: EventDict,
    *,
    include_frames: bool = False,
) -> EventDict:
    """Capture safe exception metadata without raw messages."""

    exc_info = event_dict.pop("exc_info", None)

    # Do not render externally supplied exception strings.
    event_dict.pop("exception", None)
    event_dict.pop("stack", None)
    event_dict.pop("stack_info", None)

    exception: BaseException | None = None
    traceback: TracebackType | None = None

    if exc_info is True:
        _, exception, traceback = sys.exc_info()

    elif isinstance(exc_info, BaseException):
        exception = exc_info
        traceback = exc_info.__traceback__

    elif isinstance(exc_info, tuple) and len(exc_info) == 3:
        candidate = exc_info[1]
        candidate_traceback = exc_info[2]

        if isinstance(candidate, BaseException):
            exception = candidate

        if isinstance(candidate_traceback, TracebackType):
            traceback = candidate_traceback

    if exception is None:
        return event_dict

    event_dict["error_type"] = type(exception).__name__

    event_dict["error_message"] = "Exception details suppressed by logging policy."

    if include_frames:
        frames: list[dict[str, str | int]] = []

        current = traceback

        while current is not None and len(frames) < 20:
            code = current.tb_frame.f_code

            frames.append(
                {
                    "file": Path(code.co_filename).name,
                    "function": code.co_name,
                    "line": current.tb_lineno,
                }
            )

            current = current.tb_next

        event_dict["exception_frames"] = frames

    return event_dict
