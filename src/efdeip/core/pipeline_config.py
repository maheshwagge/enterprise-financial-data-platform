"""Pipeline-specific configuration models and loading."""

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, ValidationError, model_validator

from efdeip.core.config_loader import load_yaml
from efdeip.core.config_models import (
    ConfigurationModel,
    RetryConfig,
)
from efdeip.core.exceptions import PipelineConfigurationError


class SourceConfig(ConfigurationModel):
    """Pipeline source configuration."""

    type: Literal["mysql", "api", "file", "kafka"]
    database: str | None = None
    table: str | None = None

    @model_validator(mode="after")
    def validate_mysql_source(self) -> Self:
        """Require database and table for MySQL sources."""

        if self.type == "mysql" and not (
            self.database and self.table
        ):
            raise ValueError(
                "MySQL sources require database and table."
            )

        return self


class ExtractionConfig(ConfigurationModel):
    """Data extraction configuration."""

    strategy: Literal["full", "incremental", "cdc"]

    batch_size: int = Field(
        default=10000,
        ge=1,
        le=1000000,
    )

    watermark_column: str | None = None
    cursor_column: str | None = None
    overlap_seconds: int = Field(default=300, ge=0)

    @model_validator(mode="after")
    def validate_incremental_strategy(self) -> Self:
        """Require composite cursor fields for incremental loads."""

        if self.strategy == "incremental" and not (
            self.watermark_column and self.cursor_column
        ):
            raise ValueError(
                "Incremental extraction requires watermark and cursor columns."
            )

        return self


class DestinationConfig(ConfigurationModel):
    """Pipeline destination configuration."""

    layer: Literal["bronze", "silver", "gold"]
    format: Literal["parquet", "delta", "json", "csv"]

    path: str = Field(min_length=1)

    compression: Literal[
        "snappy",
        "gzip",
        "zstd",
        "none",
    ] = "snappy"

    partition_columns: tuple[str, ...] = ()


class QualityConfig(ConfigurationModel):
    """Pipeline data quality configuration."""

    schema_validation: bool = True
    reconciliation_enabled: bool = True
    quarantine_enabled: bool = True


class ScheduleConfig(ConfigurationModel):
    """Pipeline scheduling configuration."""

    cron: str = Field(min_length=1)
    timezone: Literal["UTC"] = "UTC"


class PipelineConfig(ConfigurationModel):
    """Complete pipeline configuration."""

    pipeline_name: str = Field(
        min_length=1,
        pattern=r"^[a-z][a-z0-9_]*$",
    )

    enabled: bool = True

    source: SourceConfig
    extraction: ExtractionConfig
    destination: DestinationConfig

    quality: QualityConfig = Field(
        default_factory=QualityConfig
    )

    retry: RetryConfig = Field(
        default_factory=RetryConfig
    )

    schedule: ScheduleConfig

    freshness_sla_seconds: int = Field(
        default=900,
        ge=1,
    )


def load_pipeline_config(path: Path) -> PipelineConfig:
    """Load and validate pipeline configuration."""

    data = load_yaml(path)

    try:
        return PipelineConfig.model_validate(data)

    except ValidationError as error:
        locations = [
            ".".join(str(part) for part in item["loc"])
            or "pipeline"
            for item in error.errors(
                include_url=False,
                include_context=False,
                include_input=False,
            )
        ]

        raise PipelineConfigurationError(
            "Invalid pipeline configuration fields: "
            + ", ".join(locations)
        ) from None