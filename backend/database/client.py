"""Dual-Mode Database Adapter: Local SQLite (APP_ENV=local) and AWS DynamoDB (APP_ENV=aws)."""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from abc import ABC, abstractmethod
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, TypeVar

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from backend.common.config import get_settings
from backend.common.errors import (
    IdempotencyConflictError,
    OptimisticLockConflictError,
    ValidationError,
)
from backend.database.tables import (
    ALL_TABLES,
    PARQUET_ORDERS_SQLITE_DDL,
    TableSchema,
    get_table_schema,
)

T = TypeVar("T")

_FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|ATTACH|DETACH|PRAGMA|REPLACE|CREATE|VACUUM|REINDEX)\b",
    re.IGNORECASE,
)


def _to_dynamodb_value(value: Any) -> Any:
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamodb_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_dynamodb_value(v) for v in value]
    return value


def _from_dynamodb_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {k: _from_dynamodb_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamodb_value(v) for v in value]
    return value


def _is_expired(schema: TableSchema, item: dict[str, Any], now: int | None = None) -> bool:
    if not schema.ttl_attr:
        return False
    ttl_val = item.get(schema.ttl_attr)
    if ttl_val is None:
        return False
    current = now if now is not None else int(time.time())
    return int(ttl_val) <= current


def _matches_filters(item: dict[str, Any], filters: dict[str, Any] | None) -> bool:
    if not filters:
        return True
    for k, expected in filters.items():
        if item.get(k) != expected:
            return False
    return True


class BaseDatabaseClient(ABC):
    """Unified NoSQL interface implemented for both Local SQLite and AWS DynamoDB."""

    mode: str = "base"

    @abstractmethod
    def get_item(self, table: str, pk: str, sk: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    def put_item(self, table: str, item: dict[str, Any], *, if_not_exists: bool = False) -> dict[str, Any]:
        ...

    @abstractmethod
    def update_item_with_version(
        self,
        table: str,
        pk: str,
        sk: str,
        updates: dict[str, Any],
        expected_version: int,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    def query(
        self,
        table: str,
        pk: str,
        *,
        sk_prefix: str | None = None,
        limit: int | None = None,
        ascending: bool = True,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def scan(self, table: str, *, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def delete_item(self, table: str, pk: str, sk: str) -> None:
        ...

    @abstractmethod
    def count_items(self, table: str) -> int:
        ...

    def execute_readonly_sql(self, sql: str) -> list[dict[str, Any]]:
        raise NotImplementedError("Read-only SQL simulation is only available on LocalSQLiteClient")

    def upsert_parquet_order(self, row: dict[str, Any]) -> None:
        """Populate local parquet_orders mirror for Athena SQL simulation."""

    def clear_all(self) -> None:
        """Reset all local tables (used by seed --reset and unit tests)."""


class LocalSQLiteClient(BaseDatabaseClient):
    """Thread-safe SQLite emulation of DynamoDB (PK/SK, Optimistic Lock, TTL, Athena SQL)."""

    mode: str = "local_sqlite"

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._lock = threading.RLock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            if self.db_path != ":memory:":
                cur.execute("PRAGMA journal_mode=WAL")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS kv_items (
                    table_name TEXT NOT NULL,
                    pk TEXT NOT NULL,
                    sk TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    ttl_epoch INTEGER,
                    PRIMARY KEY (table_name, pk, sk)
                )
                """
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_kv_table_pk_sk ON kv_items (table_name, pk, sk)"
            )
            cur.execute(PARQUET_ORDERS_SQLITE_DDL)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _extract_keys(self, schema: TableSchema, item: dict[str, Any]) -> tuple[str, str]:
        if schema.pk_attr not in item or schema.sk_attr not in item:
            raise ValidationError(
                f"Item for table '{schema.base_name}' must contain '{schema.pk_attr}' and '{schema.sk_attr}'"
            )
        return str(item[schema.pk_attr]), str(item[schema.sk_attr])

    def get_item(self, table: str, pk: str, sk: str) -> dict[str, Any] | None:
        schema = get_table_schema(table)
        now = int(time.time())
        with self._lock:
            row = self._conn.execute(
                "SELECT data_json, ttl_epoch FROM kv_items WHERE table_name = ? AND pk = ? AND sk = ?",
                (schema.physical_name, pk, sk),
            ).fetchone()
            if row is None:
                return None
            if row["ttl_epoch"] is not None and int(row["ttl_epoch"]) <= now:
                return None
            item = json.loads(row["data_json"])
            if _is_expired(schema, item, now):
                return None
            return item

    def put_item(self, table: str, item: dict[str, Any], *, if_not_exists: bool = False) -> dict[str, Any]:
        schema = get_table_schema(table)
        pk, sk = self._extract_keys(schema, item)
        stored = dict(item)
        version = int(stored.get("version", 1))
        ttl_epoch = int(stored[schema.ttl_attr]) if schema.ttl_attr and stored.get(schema.ttl_attr) is not None else None
        payload = json.dumps(stored, ensure_ascii=False)
        now = int(time.time())

        with self._lock:
            if if_not_exists:
                existing = self._conn.execute(
                    "SELECT ttl_epoch FROM kv_items WHERE table_name = ? AND pk = ? AND sk = ?",
                    (schema.physical_name, pk, sk),
                ).fetchone()
                if existing is not None:
                    existing_ttl = existing["ttl_epoch"]
                    if existing_ttl is None or int(existing_ttl) > now:
                        raise OptimisticLockConflictError(
                            f"Item already exists in '{schema.base_name}' for ({pk}, {sk})"
                        )
            self._conn.execute(
                """
                INSERT OR REPLACE INTO kv_items (table_name, pk, sk, data_json, version, ttl_epoch)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (schema.physical_name, pk, sk, payload, version, ttl_epoch),
            )
            self._conn.commit()
        return stored

    def update_item_with_version(
        self,
        table: str,
        pk: str,
        sk: str,
        updates: dict[str, Any],
        expected_version: int,
    ) -> dict[str, Any]:
        schema = get_table_schema(table)
        now = int(time.time())
        with self._lock:
            row = self._conn.execute(
                "SELECT data_json, version, ttl_epoch FROM kv_items WHERE table_name = ? AND pk = ? AND sk = ?",
                (schema.physical_name, pk, sk),
            ).fetchone()
            if row is None or (row["ttl_epoch"] is not None and int(row["ttl_epoch"]) <= now):
                raise OptimisticLockConflictError(
                    f"Target item ({pk}, {sk}) does not exist in '{schema.base_name}'"
                )
            current_version = int(row["version"])
            if current_version != expected_version:
                raise OptimisticLockConflictError(
                    f"Version conflict on '{schema.base_name}' ({pk}, {sk}): expected {expected_version}, got {current_version}",
                    details={"expectedVersion": expected_version, "actualVersion": current_version},
                )

            item = json.loads(row["data_json"])
            item.update(updates)
            new_version = expected_version + 1
            item["version"] = new_version
            ttl_epoch = int(item[schema.ttl_attr]) if schema.ttl_attr and item.get(schema.ttl_attr) is not None else None
            payload = json.dumps(item, ensure_ascii=False)

            cur = self._conn.execute(
                """
                UPDATE kv_items
                SET data_json = ?, version = ?, ttl_epoch = ?
                WHERE table_name = ? AND pk = ? AND sk = ? AND version = ?
                """,
                (payload, new_version, ttl_epoch, schema.physical_name, pk, sk, expected_version),
            )
            self._conn.commit()
            if cur.rowcount != 1:
                raise OptimisticLockConflictError(
                    f"Concurrent update conflict on '{schema.base_name}' ({pk}, {sk})"
                )
            return item

    def query(
        self,
        table: str,
        pk: str,
        *,
        sk_prefix: str | None = None,
        limit: int | None = None,
        ascending: bool = True,
    ) -> list[dict[str, Any]]:
        schema = get_table_schema(table)
        now = int(time.time())
        order = "ASC" if ascending else "DESC"
        params: list[Any] = [schema.physical_name, pk]
        where_extra = ""
        if sk_prefix is not None:
            escaped_prefix = (
                sk_prefix.replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            where_extra = " AND sk LIKE ? ESCAPE '\\'"
            params.append(f"{escaped_prefix}%")

        sql = (
            f"SELECT data_json, ttl_epoch FROM kv_items "
            f"WHERE table_name = ? AND pk = ?{where_extra} "
            f"ORDER BY sk {order}"
        )
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()

        results: list[dict[str, Any]] = []
        for row in rows:
            if row["ttl_epoch"] is not None and int(row["ttl_epoch"]) <= now:
                continue
            item = json.loads(row["data_json"])
            if _is_expired(schema, item, now):
                continue
            results.append(item)
            if limit is not None and len(results) >= limit:
                break
        return results

    def scan(self, table: str, *, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        schema = get_table_schema(table)
        now = int(time.time())
        with self._lock:
            rows = self._conn.execute(
                "SELECT data_json, ttl_epoch FROM kv_items WHERE table_name = ? ORDER BY pk ASC, sk ASC",
                (schema.physical_name,),
            ).fetchall()

        results: list[dict[str, Any]] = []
        for row in rows:
            if row["ttl_epoch"] is not None and int(row["ttl_epoch"]) <= now:
                continue
            item = json.loads(row["data_json"])
            if _is_expired(schema, item, now):
                continue
            if _matches_filters(item, filters):
                results.append(item)
        return results

    def delete_item(self, table: str, pk: str, sk: str) -> None:
        schema = get_table_schema(table)
        with self._lock:
            self._conn.execute(
                "DELETE FROM kv_items WHERE table_name = ? AND pk = ? AND sk = ?",
                (schema.physical_name, pk, sk),
            )
            self._conn.commit()

    def count_items(self, table: str) -> int:
        return len(self.scan(table))

    def upsert_parquet_order(self, row: dict[str, Any]) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO parquet_orders
                    (order_id, shop_id, company_id, total_amount, commission_amount, created_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["order_id"],
                    row["shop_id"],
                    row["company_id"],
                    int(row["total_amount"]),
                    int(row["commission_amount"]),
                    row["created_date"],
                    row["status"],
                ),
            )
            self._conn.commit()

    def execute_readonly_sql(self, sql: str) -> list[dict[str, Any]]:
        cleaned = sql.strip()
        if cleaned.endswith(";"):
            cleaned = cleaned[:-1].strip()
        if not cleaned or ";" in cleaned:
            raise ValidationError("Only a single SELECT statement is allowed")
        if not cleaned.upper().startswith("SELECT"):
            raise ValidationError("Athena query console only permits read-only SELECT statements")
        if _FORBIDDEN_SQL_PATTERN.search(cleaned):
            raise ValidationError("Forbidden SQL keyword detected in read-only query")

        with self._lock:
            try:
                cur = self._conn.execute(cleaned)
                rows = cur.fetchall()
            except sqlite3.Error as exc:
                raise ValidationError(f"SQL execution failed: {exc}") from exc
        return [dict(r) for r in rows]

    def clear_all(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM kv_items")
            self._conn.execute("DELETE FROM parquet_orders")
            self._conn.commit()


class DynamoDBClient(BaseDatabaseClient):
    """Production AWS DynamoDB client using boto3 with Optimistic Locking and TTL checks."""

    mode: str = "aws_dynamodb"

    def __init__(self, region_name: str | None = None) -> None:
        settings = get_settings()
        self._ddb = boto3.resource("dynamodb", region_name=region_name or settings.aws_region)

    def _table(self, base_name: str):
        schema = get_table_schema(base_name)
        return self._ddb.Table(schema.physical_name), schema

    def get_item(self, table: str, pk: str, sk: str) -> dict[str, Any] | None:
        ddb_table, schema = self._table(table)
        resp = ddb_table.get_item(Key={schema.pk_attr: pk, schema.sk_attr: sk})
        item = resp.get("Item")
        if not item:
            return None
        parsed = _from_dynamodb_value(item)
        if _is_expired(schema, parsed):
            return None
        return parsed

    def put_item(self, table: str, item: dict[str, Any], *, if_not_exists: bool = False) -> dict[str, Any]:
        ddb_table, schema = self._table(table)
        kwargs: dict[str, Any] = {"Item": _to_dynamodb_value(item)}
        if if_not_exists:
            now = int(time.time())
            if schema.ttl_attr:
                kwargs["ConditionExpression"] = (
                    "(attribute_not_exists(#pk) AND attribute_not_exists(#sk)) OR #ttl <= :now"
                )
                kwargs["ExpressionAttributeNames"] = {
                    "#pk": schema.pk_attr,
                    "#sk": schema.sk_attr,
                    "#ttl": schema.ttl_attr,
                }
                kwargs["ExpressionAttributeValues"] = {":now": now}
            else:
                kwargs["ConditionExpression"] = "attribute_not_exists(#pk) AND attribute_not_exists(#sk)"
                kwargs["ExpressionAttributeNames"] = {
                    "#pk": schema.pk_attr,
                    "#sk": schema.sk_attr,
                }
        try:
            ddb_table.put_item(**kwargs)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise OptimisticLockConflictError(f"Item already exists in '{schema.base_name}'") from exc
            raise
        return dict(item)

    def update_item_with_version(
        self,
        table: str,
        pk: str,
        sk: str,
        updates: dict[str, Any],
        expected_version: int,
    ) -> dict[str, Any]:
        ddb_table, schema = self._table(table)
        expr_names: dict[str, str] = {"#ver": "version"}
        expr_values: dict[str, Any] = {
            ":expected_ver": expected_version,
            ":new_ver": expected_version + 1,
        }
        set_clauses = ["#ver = :new_ver"]
        for idx, (attr, val) in enumerate(updates.items()):
            if attr == "version":
                continue
            name_ph = f"#f{idx}"
            val_ph = f":v{idx}"
            expr_names[name_ph] = attr
            expr_values[val_ph] = _to_dynamodb_value(val)
            set_clauses.append(f"{name_ph} = {val_ph}")

        try:
            resp = ddb_table.update_item(
                Key={schema.pk_attr: pk, schema.sk_attr: sk},
                UpdateExpression="SET " + ", ".join(set_clauses),
                ConditionExpression="#ver = :expected_ver",
                ExpressionAttributeNames=expr_names,
                ExpressionAttributeValues=expr_values,
                ReturnValues="ALL_NEW",
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise OptimisticLockConflictError(
                    f"Version conflict on '{schema.base_name}' ({pk}, {sk})"
                ) from exc
            raise
        return _from_dynamodb_value(resp["Attributes"])

    def query(
        self,
        table: str,
        pk: str,
        *,
        sk_prefix: str | None = None,
        limit: int | None = None,
        ascending: bool = True,
    ) -> list[dict[str, Any]]:
        ddb_table, schema = self._table(table)
        key_expr = Key(schema.pk_attr).eq(pk)
        if sk_prefix is not None:
            key_expr = key_expr & Key(schema.sk_attr).begins_with(sk_prefix)
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": key_expr,
            "ScanIndexForward": ascending,
        }
        if limit is not None:
            kwargs["Limit"] = limit
        results: list[dict[str, Any]] = []
        now = int(time.time())
        while True:
            resp = ddb_table.query(**kwargs)
            for raw in resp.get("Items", []):
                item = _from_dynamodb_value(raw)
                if not _is_expired(schema, item, now):
                    results.append(item)
                    if limit is not None and len(results) >= limit:
                        return results
            last_key = resp.get("LastEvaluatedKey")
            if not last_key:
                break
            kwargs["ExclusiveStartKey"] = last_key
        return results

    def scan(self, table: str, *, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        ddb_table, schema = self._table(table)
        kwargs: dict[str, Any] = {}
        results: list[dict[str, Any]] = []
        now = int(time.time())
        while True:
            resp = ddb_table.scan(**kwargs)
            for raw in resp.get("Items", []):
                item = _from_dynamodb_value(raw)
                if not _is_expired(schema, item, now) and _matches_filters(item, filters):
                    results.append(item)
            last_key = resp.get("LastEvaluatedKey")
            if not last_key:
                break
            kwargs["ExclusiveStartKey"] = last_key
        return results

    def delete_item(self, table: str, pk: str, sk: str) -> None:
        ddb_table, schema = self._table(table)
        ddb_table.delete_item(Key={schema.pk_attr: pk, schema.sk_attr: sk})

    def count_items(self, table: str) -> int:
        return len(self.scan(table))


_db_instance: BaseDatabaseClient | None = None
_db_lock = threading.Lock()


def get_db() -> BaseDatabaseClient:
    """Return process-wide DatabaseClient matching APP_ENV (local or aws)."""
    global _db_instance
    if _db_instance is not None:
        return _db_instance
    with _db_lock:
        if _db_instance is None:
            settings = get_settings()
            if settings.app_env == "aws":
                _db_instance = DynamoDBClient(region_name=settings.aws_region)
            else:
                _db_instance = LocalSQLiteClient(db_path=settings.local_db_path)
    return _db_instance


def reset_db_singleton(new_instance: BaseDatabaseClient | None = None) -> None:
    """Reset or inject DatabaseClient singleton (used in unit tests)."""
    global _db_instance
    with _db_lock:
        if isinstance(_db_instance, LocalSQLiteClient) and _db_instance is not new_instance:
            _db_instance.close()
        _db_instance = new_instance


def run_idempotent(
    key: str,
    fn: Callable[[], T],
    *,
    ttl_seconds: int = 3600,
    sort_key: str = "IDEMPOTENCY",
    db: BaseDatabaseClient | None = None,
) -> T:
    """Idempotency guard backed by Idempotency_Records table with TTL expiration.

    Matches 05-saga-asl.md section 4 state table:
    - Not found -> IN_PROGRESS -> run fn -> save COMPLETED result
    - COMPLETED -> return saved result immediately without re-running fn
    - IN_PROGRESS (unexpired) -> raise IdempotencyConflictError (409)
    - Expired -> allow re-execution
    """
    client = db or get_db()
    now = int(time.time())
    existing = client.get_item("Idempotency_Records", key, sort_key)
    if existing is not None:
        if existing.get("status") == "COMPLETED":
            return existing["result"]
        if existing.get("status") == "IN_PROGRESS":
            raise IdempotencyConflictError(
                f"Operation for key '{key}' is currently in progress",
                details={"idempotencyKey": key},
            )

    lock_record = {
        "id": key,
        "sort_key": sort_key,
        "status": "IN_PROGRESS",
        "created_at": now,
        "expiration": now + ttl_seconds,
    }
    try:
        client.put_item("Idempotency_Records", lock_record, if_not_exists=True)
    except OptimisticLockConflictError as exc:
        reread = client.get_item("Idempotency_Records", key, sort_key)
        if reread and reread.get("status") == "COMPLETED":
            return reread["result"]
        raise IdempotencyConflictError(
            f"Operation for key '{key}' is already in progress",
            details={"idempotencyKey": key},
        ) from exc

    try:
        result = fn()
    except Exception:
        client.delete_item("Idempotency_Records", key, sort_key)
        raise

    completed_record = {
        "id": key,
        "sort_key": sort_key,
        "status": "COMPLETED",
        "result": result,
        "created_at": now,
        "completed_at": int(time.time()),
        "expiration": now + ttl_seconds,
    }
    client.put_item("Idempotency_Records", completed_record)
    return result


def list_registered_table_names() -> list[str]:
    return [schema.physical_name for schema in ALL_TABLES.values()]
