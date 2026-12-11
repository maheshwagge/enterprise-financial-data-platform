"""Strongly typed configuration models."""

from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from efdeip.core.exceptions import MissingSecretError

Environment = Literal[
    "development",
    "staging",
    "production",
]

LogLevel = Literal[
    "DEBUG",
    "INFO",
    "WARNING",
    "ERROR",
    "CRITICAL",
]


class ConfigurationModel(BaseModel):
    """Common configuration model behaviour."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
        hide_input_in_errors=True,
    )


class ApplicationConfig(ConfigurationModel):
    """Application-level configuration."""

    name: str = Field(default="efdeip", min_length=1)
    version: str = "0.1.0"
    environment: Environment = "development"
    timezone: Literal["UTC"] = "UTC"
    log_level: LogLevel = "INFO"
    debug: bool = False


class MySQLConfig(ConfigurationModel):
    """MySQL connection configuration."""

    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=3306, ge=1, le=65535)
    database: str = Field(default="efdeip_control", min_length=1)
    user: str = Field(default="efdeip_app", min_length=1)

    password: SecretStr = Field(
        default_factory=lambda: SecretStr(""),
        repr=False,
    )

    pool_size: int = Field(default=5, ge=1, le=100)
    max_overflow: int = Field(default=10, ge=0, le=100)
    connect_timeout: int = Field(default=10, ge=1, le=300)
    pool_recycle: int = Field(default=1800, ge=60)
    ssl_enabled: bool = False

    def require_password(self) -> SecretStr:
        """Require a password before establishing a connection."""

        if not self.password.get_secret_value():
            raise MissingSecretError("MySQL password is not configured.")

        return self.password


class KafkaConfig(ConfigurationModel):
    """Kafka client configuration."""

    bootstrap_servers: str = Field(
        default="127.0.0.1:19092",
        min_length=1,
    )

    client_id: str = "efdeip"
    consumer_group: str = "efdeip-consumer"

    security_protocol: Literal[
        "PLAINTEXT",
        "SSL",
        "SASL_PLAINTEXT",
        "SASL_SSL",
    ] = "PLAINTEXT"

    schema_registry_url: str | None = None

    request_timeout_ms: int = Field(
        default=30000,
        ge=1000,
    )

    enable_idempotence: bool = True

    compression_type: Literal[
        "none",
        "gzip",
        "snappy",
        "lz4",
        "zstd",
    ] = "lz4"


class ObjectStorageConfig(ConfigurationModel):
    """S3-compatible object storage configuration."""

    endpoint_url: str | None = None
    region: str = "us-east-1"

    access_key: SecretStr = Field(
        default_factory=lambda: SecretStr(""),
        repr=False,
    )

    secret_key: SecretStr = Field(
        default_factory=lambda: SecretStr(""),
        repr=False,
    )

    bronze_bucket: str = "efdeip-bronze"
    silver_bucket: str = "efdeip-silver"
    gold_bucket: str = "efdeip-gold"
    system_bucket: str = "efdeip-system"

    use_ssl: bool = True

    @model_validator(mode="after")
    def validate_credentials(self) -> Self:
        """Require both explicit credentials or neither."""

        has_access_key = bool(self.access_key.get_secret_value())
        has_secret_key = bool(self.secret_key.get_secret_value())

        if has_access_key != has_secret_key:
            raise ValueError("Object storage credentials must be supplied together.")

        return self


class SnowflakeConfig(ConfigurationModel):
    """Snowflake connection configuration."""

    account: str = ""
    user: str = ""
    role: str = ""
    warehouse: str = ""
    database: str = "EFDEIP_DEV"
    schema_name: str = "RAW"

    private_key_path: str = Field(
        default="",
        repr=False,
    )

    login_timeout: int = Field(default=30, ge=1)


class RetryConfig(ConfigurationModel):
    """Shared retry configuration."""

    max_attempts: int = Field(default=3, ge=1, le=10)
    initial_delay_seconds: float = Field(default=1.0, gt=0)
    max_delay_seconds: float = Field(default=60.0, gt=0)
    jitter: bool = True

    @model_validator(mode="after")
    def validate_retry_delays(self) -> Self:
        """Validate retry delay ordering."""

        if self.max_delay_seconds < self.initial_delay_seconds:
            raise ValueError("Maximum retry delay must not be below initial delay.")

        return self


class MonitoringConfig(ConfigurationModel):
    """Platform monitoring configuration."""

    enabled: bool = True
    metrics_enabled: bool = True
    metrics_port: int = Field(default=9090, ge=1, le=65535)
    health_check_interval_seconds: int = Field(default=30, ge=1)


class LoggingConfig(ConfigurationModel):
    """Central logging configuration."""

    format: Literal["console", "json"] = "console"

    console_enabled: bool = True
    file_enabled: bool = False

    file_path: str = Field(
        default="logs/efdeip.log",
        min_length=1,
    )

    max_bytes: int = Field(
        default=10485760,
        ge=1024,
    )

    backup_count: int = Field(
        default=5,
        ge=1,
        le=100,
    )

    include_exception_frames: bool = False

    @model_validator(mode="after")
    def validate_handlers(self) -> Self:
        """Require at least one logging destination."""

        if not self.console_enabled and not self.file_enabled:
            raise ValueError("At least one logging handler must be enabled.")

        return self


class Settings(BaseSettings):
    """Central validated platform settings."""

    model_config = SettingsConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
        hide_input_in_errors=True,
        env_prefix="EFDEIP_INTERNAL_",
    )

    application: ApplicationConfig = Field(default_factory=ApplicationConfig)

    mysql: MySQLConfig = Field(default_factory=MySQLConfig)
    kafka: KafkaConfig = Field(default_factory=KafkaConfig)

    object_storage: ObjectStorageConfig = Field(default_factory=ObjectStorageConfig)

    snowflake: SnowflakeConfig = Field(default_factory=SnowflakeConfig)

    retry: RetryConfig = Field(default_factory=RetryConfig)

    monitoring: MonitoringConfig = Field(default_factory=MonitoringConfig)

    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    @model_validator(mode="after")
    def validate_production_settings(self) -> Self:
        """Enforce minimum production security settings."""

        if self.application.environment != "production":
            return self

        if self.application.debug:
            raise ValueError("Debug mode must be disabled in production.")

        if not self.mysql.ssl_enabled:
            raise ValueError("MySQL SSL must be enabled in production.")

        if not self.object_storage.use_ssl:
            raise ValueError("Object storage SSL must be enabled in production.")

        if self.kafka.security_protocol not in {"SSL", "SASL_SSL"}:
            raise ValueError("Kafka must use encrypted transport in production.")

        if self.logging.format != "json":
            raise ValueError("Production logging must use JSON format.")

        return self
