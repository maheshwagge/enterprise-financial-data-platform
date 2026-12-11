"""Unit tests for pipeline configuration."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from efdeip.core.exceptions import PipelineConfigurationError
from efdeip.core.pipeline_config import (
    DestinationConfig,
    ExtractionConfig,
    SourceConfig,
    load_pipeline_config,
)

pytestmark = pytest.mark.unit


def test_load_transaction_pipeline(
    project_root: Path,
) -> None:
    pipeline = load_pipeline_config(
        project_root
        / "configs"
        / "pipelines"
        / "transactions.yaml"
    )

    assert pipeline.pipeline_name == "mysql_transactions_batch"
    assert pipeline.source.type == "mysql"
    assert pipeline.extraction.batch_size == 10000
    assert pipeline.destination.layer == "bronze"


def test_full_extraction_without_watermark() -> None:
    config = ExtractionConfig(strategy="full")

    assert config.watermark_column is None


def test_incremental_requires_watermark() -> None:
    with pytest.raises(ValidationError):
        ExtractionConfig(
            strategy="incremental",
            cursor_column="transaction_id",
        )


def test_incremental_requires_cursor() -> None:
    with pytest.raises(ValidationError):
        ExtractionConfig(
            strategy="incremental",
            watermark_column="updated_at",
        )


def test_valid_incremental_configuration() -> None:
    config = ExtractionConfig(
        strategy="incremental",
        watermark_column="updated_at",
        cursor_column="transaction_id",
    )

    assert config.overlap_seconds == 300


@pytest.mark.parametrize(
    "batch_size",
    [0, -1, 1000001],
)
def test_invalid_batch_size(batch_size: int) -> None:
    with pytest.raises(ValidationError):
        ExtractionConfig(
            strategy="full",
            batch_size=batch_size,
        )


def test_mysql_source_requires_database() -> None:
    with pytest.raises(ValidationError):
        SourceConfig(
            type="mysql",
            table="transactions",
        )


def test_mysql_source_requires_table() -> None:
    with pytest.raises(ValidationError):
        SourceConfig(
            type="mysql",
            database="payments_db",
        )


def test_valid_mysql_source() -> None:
    source = SourceConfig(
        type="mysql",
        database="payments_db",
        table="transactions",
    )

    assert source.table == "transactions"


def test_destination_partition_columns() -> None:
    destination = DestinationConfig(
        layer="bronze",
        format="parquet",
        path="mysql/transactions",
        partition_columns=("ingestion_date",),
    )

    assert destination.partition_columns == (
        "ingestion_date",
    )


def test_invalid_pipeline_file(tmp_path: Path) -> None:
    path = tmp_path / "invalid.yaml"

    path.write_text(
        "pipeline_name: invalid-pipeline\n",
        encoding="utf-8",
    )

    with pytest.raises(PipelineConfigurationError):
        load_pipeline_config(path)