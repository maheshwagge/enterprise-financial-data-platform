"""Verify EFDEIP MySQL connectivity."""

from dataclasses import asdict
from pathlib import Path

from efdeip.core.config import get_settings
from efdeip.core.logger import get_logger
from efdeip.database.engine import create_database_engine
from efdeip.database.health import check_database_health
from efdeip.database.metrics import collect_pool_metrics
from efdeip.database.repository import (
    InfrastructureMetadataRepository,
)
from efdeip.database.url_builder import build_mysql_url

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "configs"


def main() -> int:
    settings = get_settings(config_dir=CONFIG_DIR)

    mysql = settings.mysql

    logger = get_logger(__name__)

    url = build_mysql_url(
        host=mysql.host,
        port=mysql.port,
        database=mysql.database,
        username=mysql.user,
        password=mysql.password,
    )

    engine = create_database_engine(
        url,
        pool_size=mysql.pool_size,
        max_overflow=mysql.max_overflow,
        connect_timeout=mysql.connect_timeout,
        pool_recycle=mysql.pool_recycle,
        ssl_enabled=mysql.ssl_enabled,
    )

    try:
        health = check_database_health(engine)

        logger.info(
            "database_health_checked",
            **asdict(health),
        )

        if not health.healthy:
            print("[FAIL] Database health check")
            return 1

        repository = InfrastructureMetadataRepository(engine)

        records = repository.get_all_metadata()

        print("[PASS] Database connectivity")
        print(f"[PASS] Database: {health.database}")
        print(f"[PASS] Latency: {health.latency_ms} ms")
        print(f"[PASS] Metadata records: {len(records)}")

        for record in records:
            print(f"{record['metadata_key']}: {record['metadata_value']}")

        metrics = collect_pool_metrics(engine)

        logger.info(
            "database_pool_metrics",
            **asdict(metrics),
        )

        print("[PASS] Connection pool verification")

        return 0

    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
