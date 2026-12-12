"""Initialize and validate local S3-compatible storage."""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import (
    ClientError,
    ConnectionClosedError,
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
)
from dotenv import dotenv_values

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

PROJECT_ROOT = Path(__file__).resolve().parents[2]

BUCKET_SETTINGS = (
    "S3_BRONZE_BUCKET",
    "S3_SILVER_BUCKET",
    "S3_GOLD_BUCKET",
    "S3_SYSTEM_BUCKET",
)

STORAGE_WRITE_MAX_ATTEMPTS = 8

STORAGE_WRITE_INITIAL_DELAY = 3.0

STORAGE_WRITE_MAX_DELAY = 10.0

TRANSIENT_STORAGE_STATUS_CODES = frozenset(
    {
        429,
        500,
        502,
        503,
        504,
    }
)

TRANSIENT_STORAGE_EXCEPTIONS = (
    ConnectionClosedError,
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
)


class StorageBootstrap:
    """Manage local object storage initialization."""

    def __init__(self) -> None:
        self.config = dotenv_values(
            PROJECT_ROOT / ".env",
            interpolate=False,
        )

        self.endpoint = self.require("S3_ENDPOINT_URL")

        port = self.config.get("S3_HOST_PORT") or "9000"

        if self.endpoint != f"http://127.0.0.1:{port}":
            raise ValueError("Bootstrap is restricted to local storage.")

        self.region = self.config.get("S3_REGION") or "us-east-1"

        self.buckets = [self.require(key) for key in BUCKET_SETTINGS]

    def require(self, key: str) -> str:
        """Read a required configuration value."""

        value = self.config.get(key)

        if not value or not value.strip():
            raise ValueError(f"Missing required setting: {key}")

        return value

    def create_client(
        self,
        *,
        admin: bool = False,
    ) -> S3Client:
        """Create an authenticated S3 client."""

        access_key_setting = "S3_ADMIN_ACCESS_KEY" if admin else "S3_ACCESS_KEY"

        secret_key_setting = "S3_ADMIN_SECRET_KEY" if admin else "S3_SECRET_KEY"

        return boto3.client(
            "s3",
            endpoint_url=self.endpoint,
            aws_access_key_id=self.require(access_key_setting),
            aws_secret_access_key=self.require(secret_key_setting),
            region_name=self.region,
            config=Config(
                signature_version="s3v4",
                connect_timeout=3,
                read_timeout=5,
                retries={
                    "max_attempts": 1,
                    "mode": "standard",
                },
                s3={
                    "addressing_style": "path",
                },
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    def wait_until_ready(
        self,
        timeout_seconds: float = 120.0,
        retry_interval_seconds: float = 3.0,
    ) -> None:
        """Wait until the authenticated S3 endpoint becomes available."""

        if timeout_seconds <= 0:
            raise ValueError("Timeout must be greater than zero.")

        if retry_interval_seconds <= 0:
            raise ValueError("Retry interval must be greater than zero.")

        client = self.create_client(admin=True)

        started_at = time.monotonic()
        deadline = started_at + timeout_seconds

        attempt = 0
        last_error: Exception | None = None

        retryable_errors = (
            ConnectionClosedError,
            ConnectTimeoutError,
            EndpointConnectionError,
            ReadTimeoutError,
        )

        print("[INFO] Waiting for S3 endpoint readiness...")

        try:
            while time.monotonic() < deadline:
                attempt += 1

                try:
                    client.list_buckets()

                    elapsed = time.monotonic() - started_at

                    print(f"[PASS] S3 endpoint ready after {elapsed:.2f}s ({attempt} attempt(s)).")

                    return

                except retryable_errors as exc:
                    last_error = exc

                    print(f"[WAIT] Attempt {attempt}: {type(exc).__name__}")

                except ClientError as exc:
                    status_code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0)

                    if status_code not in {429, 500, 502, 503, 504}:
                        raise

                    last_error = exc

                    print(f"[WAIT] Attempt {attempt}: HTTP {status_code}")

                remaining = deadline - time.monotonic()

                if remaining > 0:
                    time.sleep(min(retry_interval_seconds, remaining))

            raise TimeoutError(
                "S3 endpoint did not become ready "
                f"within {timeout_seconds:.0f} seconds "
                f"after {attempt} attempt(s)."
            ) from last_error

        finally:
            client.close()

    def initialize_buckets(self) -> None:
        """Create missing data lake buckets."""

        if self.region != "us-east-1":
            raise ValueError("Local SeaweedFS infrastructure requires S3_REGION=us-east-1.")

        client = self.create_client(admin=True)

        try:
            response = client.list_buckets()

            existing_buckets = {
                bucket["Name"] for bucket in response.get("Buckets", []) if "Name" in bucket
            }

            for bucket_name in self.buckets:
                if bucket_name in existing_buckets:
                    print(f"[PASS] Bucket already exists: {bucket_name}")
                    continue

                client.create_bucket(Bucket=bucket_name)

                print(f"[PASS] Bucket created: {bucket_name}")

        finally:
            client.close()

    def validate_application_access(self) -> None:
        """Validate application storage permissions."""

        client = self.create_client()

        try:
            for bucket in self.buckets:
                client.list_objects_v2(
                    Bucket=bucket,
                    MaxKeys=1,
                )

                print(f"[PASS] List access: {bucket}")

        finally:
            client.close()

        bucket = self.buckets[-1]

        key = "smoke/infrastructure.txt"

        payload = b"EFDEIP S3 infrastructure smoke test"

        self.wait_for_write_readiness(
            bucket=bucket,
            key=key,
            payload=payload,
        )

        print("[PASS] Application read/write verification.")

    def validate_invalid_credentials(self) -> None:
        """Ensure invalid credentials are rejected."""

        client = boto3.client(
            "s3",
            endpoint_url=self.endpoint,
            aws_access_key_id="invalid-efdeip-user",
            aws_secret_access_key=uuid4().hex,
            region_name=self.region,
            config=Config(
                signature_version="s3v4",
                connect_timeout=3,
                read_timeout=5,
                s3={"addressing_style": "path"},
            ),
        )

        try:
            client.list_objects_v2(
                Bucket=self.require("S3_SYSTEM_BUCKET"),
                MaxKeys=1,
            )

        except ClientError as error:
            status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")

            if status not in (401, 403):
                raise

            print("[PASS] Invalid credentials rejected.")

        else:
            raise RuntimeError("SECURITY FAILURE: Invalid credentials accepted.")

    def validate_bucket_restrictions(self) -> None:
        """Ensure the application cannot create arbitrary buckets."""

        client = self.create_client()

        probe_bucket = f"efdeip-denied-{uuid4().hex[:12]}"

        try:
            client.create_bucket(Bucket=probe_bucket)

        except ClientError as error:
            status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")

            if status not in (401, 403):
                raise

            print("[PASS] Unauthorized bucket creation rejected.")

        else:
            admin = self.create_client(admin=True)

            admin.delete_bucket(Bucket=probe_bucket)

            raise RuntimeError("SECURITY FAILURE: Application created an unauthorized bucket.")

    def wait_for_write_readiness(
        self,
        *,
        bucket: str,
        key: str,
        payload: bytes,
        max_attempts: int = STORAGE_WRITE_MAX_ATTEMPTS,
        initial_delay: float = STORAGE_WRITE_INITIAL_DELAY,
        max_delay: float = STORAGE_WRITE_MAX_DELAY,
    ) -> None:
        """Verify object storage write and read readiness."""

        if max_attempts < 1:
            raise ValueError("max_attempts must be positive.")

        if initial_delay <= 0 or max_delay <= 0:
            raise ValueError("Retry delays must be positive.")

        started_at = time.monotonic()
        delay = min(initial_delay, max_delay)

        last_error: Exception | None = None

        print("[INFO] Waiting for S3 data-plane readiness...")

        client = self.create_client()

        try:
            for attempt in range(1, max_attempts + 1):
                try:
                    client.put_object(
                        Bucket=bucket,
                        Key=key,
                        Body=payload,
                        ContentType="text/plain",
                    )

                    response = client.get_object(
                        Bucket=bucket,
                        Key=key,
                    )

                    body = response["Body"]

                    try:
                        actual_payload = body.read()
                    finally:
                        body.close()

                    if actual_payload != payload:
                        raise RuntimeError("Storage readiness payload mismatch.")

                    elapsed = time.monotonic() - started_at

                    print(
                        f"[PASS] S3 data-plane ready after {elapsed:.2f}s ({attempt} attempt(s))."
                    )

                    return

                except TRANSIENT_STORAGE_EXCEPTIONS as exc:
                    last_error = exc

                except ClientError as exc:
                    status_code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")

                    if status_code not in TRANSIENT_STORAGE_STATUS_CODES:
                        raise

                    last_error = exc

                if attempt == max_attempts:
                    break

                print(
                    f"[WAIT] S3 data-plane attempt "
                    f"{attempt}/{max_attempts}: "
                    f"{type(last_error).__name__}. "
                    f"Retrying in {delay:.1f}s."
                )

                time.sleep(delay)

                delay = min(delay * 2, max_delay)

            raise TimeoutError(
                f"S3 data-plane readiness failed after {max_attempts} attempts."
            ) from last_error

        finally:
            client.close()


def main() -> int:
    """Execute storage initialization or validation."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--check-only",
        action="store_true",
    )

    args = parser.parse_args()

    storage = StorageBootstrap()

    storage.wait_until_ready()

    if not args.check_only:
        storage.initialize_buckets()

    storage.validate_application_access()
    storage.validate_invalid_credentials()
    storage.validate_bucket_restrictions()

    print("[PASS] Object storage validation completed.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
