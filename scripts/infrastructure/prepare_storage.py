"""Generate local SeaweedFS authentication configuration."""

import json
from pathlib import Path

from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ENV_FILE = PROJECT_ROOT / ".env"

OUTPUT_FILE = (
    PROJECT_ROOT / "secrets" / "seaweedfs-s3.json"
)

BUCKET_SETTINGS = (
    "S3_BRONZE_BUCKET",
    "S3_SILVER_BUCKET",
    "S3_GOLD_BUCKET",
    "S3_SYSTEM_BUCKET",
)


def main() -> int:
    """Generate the local authentication file."""

    config = dotenv_values(
        ENV_FILE,
        interpolate=False,
    )

    def require(key: str) -> str:
        value = config.get(key)

        if not value or not value.strip():
            raise ValueError(
                f"Missing required setting: {key}"
            )

        return value

    admin_access_key = require("S3_ADMIN_ACCESS_KEY")
    admin_secret_key = require("S3_ADMIN_SECRET_KEY")

    app_access_key = require("S3_ACCESS_KEY")
    app_secret_key = require("S3_SECRET_KEY")

    if admin_access_key == app_access_key:
        raise ValueError(
            "Administrator and application identities "
            "must be different."
        )

    if admin_secret_key == app_secret_key:
        raise ValueError(
            "Administrator and application secrets "
            "must be different."
        )

    if min(len(admin_secret_key), len(app_secret_key)) < 16:
        raise ValueError(
            "Storage secrets must contain at least 16 characters."
        )

    buckets = [
        require(setting)
        for setting in BUCKET_SETTINGS
    ]

    if len(set(buckets)) != len(buckets):
        raise ValueError("Bucket names must be unique.")

    app_actions = [
        f"{action}:{bucket}"
        for bucket in buckets
        for action in ("Read", "Write", "List")
    ]

    identities = {
        "identities": [
            {
                "name": "efdeip_admin",
                "credentials": [
                    {
                        "accessKey": admin_access_key,
                        "secretKey": admin_secret_key,
                    }
                ],
                "actions": [
                    "Admin",
                    "Read",
                    "Write",
                    "List",
                    "Tagging",
                ],
            },
            {
                "name": "efdeip_application",
                "credentials": [
                    {
                        "accessKey": app_access_key,
                        "secretKey": app_secret_key,
                    }
                ],
                "actions": app_actions,
            },
        ]
    }

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_FILE.write_text(
        json.dumps(identities, indent=2),
        encoding="utf-8",
    )

    print("[PASS] Storage authentication file generated.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())