"""Reusable database repository abstraction."""

from sqlalchemy.engine import Engine

from efdeip.database.executor import (
    Parameters,
    QueryExecutor,
    Record,
)


class BaseRepository:
    """Base class for domain-specific repositories."""

    def __init__(self, engine: Engine) -> None:
        self.executor = QueryExecutor(engine)

    def fetch_all(
        self,
        query: str,
        parameters: Parameters | None = None,
    ) -> list[Record]:
        return self.executor.fetch_all(
            query,
            parameters,
        )

    def fetch_one(
        self,
        query: str,
        parameters: Parameters | None = None,
    ) -> Record | None:
        return self.executor.fetch_one(
            query,
            parameters,
        )

    def execute(
        self,
        query: str,
        parameters: Parameters | None = None,
    ) -> int:
        return self.executor.execute(
            query,
            parameters,
        )


class InfrastructureMetadataRepository(BaseRepository):
    """Read infrastructure control metadata."""

    def get_metadata(
        self,
        key: str,
    ) -> Record | None:
        return self.fetch_one(
            """
            SELECT
                metadata_key,
                metadata_value
            FROM infrastructure_metadata
            WHERE metadata_key = :metadata_key
            """,
            {"metadata_key": key},
        )

    def get_all_metadata(self) -> list[Record]:
        return self.fetch_all(
            """
            SELECT
                metadata_key,
                metadata_value
            FROM infrastructure_metadata
            ORDER BY metadata_key
            """
        )
