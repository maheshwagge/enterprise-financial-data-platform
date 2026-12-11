"""Custom exception hierarchy for the EFDEIP platform."""


class EFDEIPError(Exception):
    """Base exception for all platform errors."""


class ConfigurationError(EFDEIPError):
    """Base exception for configuration-related errors."""


class ConfigurationFileNotFoundError(ConfigurationError):
    """Raised when a required configuration file is missing."""


class ConfigurationParseError(ConfigurationError):
    """Raised when configuration content cannot be parsed."""


class ConfigurationValidationError(ConfigurationError):
    """Raised when configuration values are invalid."""


class UnsupportedEnvironmentError(ConfigurationError):
    """Raised when an unsupported environment is requested."""


class MissingSecretError(ConfigurationError):
    """Raised when a required service credential is unavailable."""


class PipelineConfigurationError(ConfigurationError):
    """Raised when pipeline configuration is invalid."""
