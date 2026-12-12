from unittest.mock import MagicMock

import pytest
from botocore.exceptions import (
    ClientError,
    ConnectionClosedError,
    EndpointConnectionError,
    ReadTimeoutError,
)
from scripts.infrastructure.storage_bootstrap import (
    StorageBootstrap,
)

pytestmark = pytest.mark.unit


@pytest.fixture
def storage() -> StorageBootstrap:
    return StorageBootstrap.__new__(StorageBootstrap)


@pytest.fixture
def client() -> MagicMock:
    return MagicMock()


def test_write_readiness_immediate_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = StorageBootstrap.__new__(StorageBootstrap)

    client = MagicMock()

    payload = b"test payload"

    client.get_object.return_value = {"Body": MagicMock(**{"read.return_value": payload})}

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    storage.wait_for_write_readiness(
        bucket="efdeip-system",
        key="smoke/test.txt",
        payload=payload,
    )

    client.put_object.assert_called_once()
    client.get_object.assert_called_once()
    client.close.assert_called_once()


def test_write_readiness_recovers_from_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = StorageBootstrap.__new__(StorageBootstrap)

    client = MagicMock()

    payload = b"test payload"

    client.put_object.side_effect = [
        ReadTimeoutError(endpoint_url="http://127.0.0.1:9000"),
        {},
    ]

    client.get_object.return_value = {"Body": MagicMock(**{"read.return_value": payload})}

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    monkeypatch.setattr(
        "scripts.infrastructure.storage_bootstrap.time.sleep",
        lambda seconds: None,
    )

    storage.wait_for_write_readiness(
        bucket="efdeip-system",
        key="smoke/test.txt",
        payload=payload,
    )

    assert client.put_object.call_count == 2

    client.close.assert_called_once()


def test_write_readiness_exhausts_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = StorageBootstrap.__new__(StorageBootstrap)

    client = MagicMock()

    client.put_object.side_effect = ReadTimeoutError(endpoint_url="http://127.0.0.1:9000")

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    monkeypatch.setattr(
        "scripts.infrastructure.storage_bootstrap.time.sleep",
        lambda seconds: None,
    )

    with pytest.raises(
        TimeoutError,
        match="S3 data-plane readiness failed",
    ):
        storage.wait_for_write_readiness(
            bucket="efdeip-system",
            key="smoke/test.txt",
            payload=b"test payload",
            max_attempts=3,
        )

    assert client.put_object.call_count == 3

    client.close.assert_called_once()


def test_write_readiness_does_not_retry_access_denied(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = StorageBootstrap.__new__(StorageBootstrap)

    client = MagicMock()

    client.put_object.side_effect = ClientError(
        {
            "Error": {
                "Code": "AccessDenied",
                "Message": "Access denied",
            },
            "ResponseMetadata": {
                "HTTPStatusCode": 403,
            },
        },
        "PutObject",
    )

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    with pytest.raises(ClientError):
        storage.wait_for_write_readiness(
            bucket="efdeip-system",
            key="smoke/test.txt",
            payload=b"test payload",
        )

    client.put_object.assert_called_once()
    client.close.assert_called_once()


def test_write_readiness_rejects_payload_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = StorageBootstrap.__new__(StorageBootstrap)

    client = MagicMock()

    body = MagicMock()
    body.read.return_value = b"incorrect payload"

    client.get_object.return_value = {
        "Body": body,
    }

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    with pytest.raises(
        RuntimeError,
        match="Storage readiness payload mismatch",
    ):
        storage.wait_for_write_readiness(
            bucket="efdeip-system",
            key="smoke/test.txt",
            payload=b"expected payload",
        )

    body.close.assert_called_once()
    client.close.assert_called_once()


def test_storage_ready_immediately(
    storage: StorageBootstrap,
    client: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    storage.wait_until_ready(
        timeout_seconds=1,
        retry_interval_seconds=0.01,
    )

    client.list_buckets.assert_called_once()
    client.close.assert_called_once()


def test_retry_connection_closed(
    storage: StorageBootstrap,
    client: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client.list_buckets.side_effect = [
        ConnectionClosedError(endpoint_url="http://127.0.0.1:9000/"),
        {"Buckets": []},
    ]

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    storage.wait_until_ready(
        timeout_seconds=1,
        retry_interval_seconds=0.01,
    )

    assert client.list_buckets.call_count == 2
    client.close.assert_called_once()


def test_retry_endpoint_connection_error(
    storage: StorageBootstrap,
    client: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client.list_buckets.side_effect = [
        EndpointConnectionError(endpoint_url="http://127.0.0.1:9000/"),
        {"Buckets": []},
    ]

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    storage.wait_until_ready(
        timeout_seconds=1,
        retry_interval_seconds=0.01,
    )

    assert client.list_buckets.call_count == 2


def test_retry_service_unavailable(
    storage: StorageBootstrap,
    client: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client.list_buckets.side_effect = [
        ClientError(
            {
                "Error": {
                    "Code": "ServiceUnavailable",
                    "Message": "Temporarily unavailable",
                },
                "ResponseMetadata": {
                    "HTTPStatusCode": 503,
                },
            },
            "ListBuckets",
        ),
        {"Buckets": []},
    ]

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    storage.wait_until_ready(
        timeout_seconds=1,
        retry_interval_seconds=0.01,
    )

    assert client.list_buckets.call_count == 2


def test_authentication_failure_not_retried(
    storage: StorageBootstrap,
    client: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client.list_buckets.side_effect = ClientError(
        {
            "Error": {
                "Code": "AccessDenied",
                "Message": "Access denied",
            },
            "ResponseMetadata": {
                "HTTPStatusCode": 403,
            },
        },
        "ListBuckets",
    )

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    with pytest.raises(ClientError):
        storage.wait_until_ready(
            timeout_seconds=1,
            retry_interval_seconds=0.01,
        )

    client.list_buckets.assert_called_once()
    client.close.assert_called_once()


def test_readiness_timeout(
    storage: StorageBootstrap,
    client: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client.list_buckets.side_effect = ConnectionClosedError(endpoint_url="http://127.0.0.1:9000/")

    monkeypatch.setattr(
        storage,
        "create_client",
        lambda **kwargs: client,
    )

    with pytest.raises(TimeoutError):
        storage.wait_until_ready(
            timeout_seconds=0.1,
            retry_interval_seconds=0.01,
        )

    client.close.assert_called_once()


@pytest.mark.parametrize(
    ("timeout", "interval"),
    [
        (0, 1),
        (-1, 1),
        (1, 0),
        (1, -1),
    ],
)
def test_invalid_readiness_configuration(
    storage: StorageBootstrap,
    timeout: float,
    interval: float,
) -> None:
    with pytest.raises(ValueError):
        storage.wait_until_ready(
            timeout_seconds=timeout,
            retry_interval_seconds=interval,
        )


@pytest.mark.parametrize(
    "method_name",
    [
        "create_client",
        "wait_until_ready",
        "initialize_buckets",
        "validate_application_access",
        "validate_invalid_credentials",
        "validate_bucket_restrictions",
    ],
)
def test_storage_bootstrap_required_methods(
    method_name: str,
) -> None:
    assert callable(getattr(StorageBootstrap, method_name, None)), (
        f"Required method missing: {method_name}"
    )
