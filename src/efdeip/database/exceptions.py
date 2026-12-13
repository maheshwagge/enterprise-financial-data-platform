"""Database-specific application exceptions."""


class DatabaseError(Exception):
    """Base exception for database operations."""


class DatabaseConfigurationError(DatabaseError):
    """Invalid or incomplete database configuration."""


class DatabaseConnectionError(DatabaseError):
    """Unable to establish or maintain a database connection."""


class DatabaseQueryError(DatabaseError):
    """Database query execution failed."""


class DatabaseTransactionError(DatabaseError):
    """Database transaction failed."""


class DatabaseRetryExhaustedError(DatabaseError):
    """All permitted database retry attempts were exhausted."""


class DatabaseHealthCheckError(DatabaseError):
    """Database health verification failed."""
