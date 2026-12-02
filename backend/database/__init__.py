"""Database and cache accessors for Dual-Mode (Local SQLite/Memory <-> AWS DynamoDB/Redis)."""

from backend.database.client import (
    BaseDatabaseClient,
    DynamoDBClient,
    LocalSQLiteClient,
    get_db,
    reset_db_singleton,
    run_idempotent,
)
from backend.database.redis_client import CacheClient, get_cache, reset_cache_singleton
from backend.database.tables import (
    ALL_TABLES,
    PERSON_B_TABLES,
    REFERENCE_TABLES,
    TableSchema,
    get_table_schema,
)

__all__ = [
    "BaseDatabaseClient",
    "LocalSQLiteClient",
    "DynamoDBClient",
    "get_db",
    "reset_db_singleton",
    "run_idempotent",
    "CacheClient",
    "get_cache",
    "reset_cache_singleton",
    "TableSchema",
    "PERSON_B_TABLES",
    "REFERENCE_TABLES",
    "ALL_TABLES",
    "get_table_schema",
]
