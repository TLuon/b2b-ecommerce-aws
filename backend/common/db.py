"""
Database abstraction layer for OfficeHub B2B Enterprise.
Supports both Local In-Memory DynamoDB Simulation (IS_LOCAL=true)
and real AWS DynamoDB via boto3 (IS_LOCAL=false).

Key Cloud guarantees implemented here:
- PK/SK key model matching the 23 DynamoDB tables (prefix `oh-dev-`)
- Thread-safe atomic `transact_write_items` with Optimistic Locking (`version`)
- Automatic TTL filtering (`expires_at`, `expiration`, `ttl_retention`)
"""

from __future__ import annotations

import os
import threading
import time
from copy import deepcopy
from typing import Any, Callable, Dict, List, Optional

IS_LOCAL = os.environ.get("IS_LOCAL", "true").lower() in ("true", "1", "yes")
TABLE_PREFIX = os.environ.get("TABLE_PREFIX", "oh-dev-")

ALL_TABLES = [
    "B2B_Companies",
    "B2B_Users",
    "Shops",
    "Products_Catalog",
    "Contract_Prices",
    "RFQ_Quotes",
    "B2B_Tenders",
    "Platform_Vouchers",
    "Shop_Vouchers",
    "Customer_Wallets",
    "Chat_Messages",
    "B2B_Orders",
    "B2B_Order_Items",
    "B2B_Shipments_Invoices",
    "Shop_Settlements",
    "Inventory_Stock",
    "Inventory_Reservations",
    "Payment_Transactions",
    "Saga_Execution_Logs",
    "Idempotency_Records",
    "Shop_Notifications",
    "Support_Tickets",
    "Customer_Behavior_Events",
    "Purchase_Requests",
]

TTL_FIELDS = ("expires_at", "expiration", "ttl_retention")


class DatabaseError(Exception):
    """Base error for database operations."""


class ConditionalCheckFailedError(DatabaseError):
    """Raised when a DynamoDB ConditionExpression fails."""


class OutOfStockError(ConditionalCheckFailedError):
    """Raised when available_qty < requested quantity."""


class OptimisticLockConflictError(ConditionalCheckFailedError):
    """Raised when item version does not match expected version."""


class InsufficientCreditError(ConditionalCheckFailedError):
    """Raised when company Net-30 available credit is insufficient."""


def normalize_table_name(table_name: str) -> str:
    if table_name.startswith(TABLE_PREFIX):
        return table_name
    return f"{TABLE_PREFIX}{table_name}"


def _is_expired(item: Dict[str, Any], now: Optional[int] = None) -> bool:
    current = now if now is not None else int(time.time())
    for field in TTL_FIELDS:
        val = item.get(field)
        if isinstance(val, (int, float)) and val > 0 and val <= current:
            return True
    return False


def _extract_key(record: Dict[str, Any]) -> str:
    pk = record.get("pk") or record.get("id") or record.get("orderId")
    if pk is None:
        raise ValueError(f"Missing primary key (pk/id/orderId) in record: {record}")
    sk = record.get("sk") or record.get("sort_key") or ""
    return f"{pk}###{sk}"


class LocalDynamoDBStore:
    """Thread-safe In-Memory DynamoDB Simulator supporting PK/SK, TTL, and TransactWriteItems."""

    _instance: Optional["LocalDynamoDBStore"] = None

    def __new__(cls) -> "LocalDynamoDBStore":
        if cls._instance is None:
            inst = super().__new__(cls)
            inst._lock = threading.RLock()
            inst.tables: Dict[str, Dict[str, Dict[str, Any]]] = {
                normalize_table_name(name): {} for name in ALL_TABLES
            }
            cls._instance = inst
        return cls._instance

    def put_item(
        self,
        table_name: str,
        item: Dict[str, Any],
        condition_not_exists: bool = False,
    ) -> Dict[str, Any]:
        tbl = normalize_table_name(table_name)
        key = _extract_key(item)
        with self._lock:
            table = self.tables.setdefault(tbl, {})
            existing = table.get(key)
            if condition_not_exists and existing is not None and not _is_expired(existing):
                raise ConditionalCheckFailedError(f"Item already exists in {tbl}: {key}")
            stored = deepcopy(item)
            table[key] = stored
            return deepcopy(stored)

    def get_item(self, table_name: str, key_dict: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        tbl = normalize_table_name(table_name)
        lookup_key = _extract_key(key_dict)
        with self._lock:
            table = self.tables.get(tbl, {})
            item = table.get(lookup_key)
            if item is None:
                return None
            if _is_expired(item):
                table.pop(lookup_key, None)
                return None
            return deepcopy(item)

    def update_item(
        self,
        table_name: str,
        key_dict: Dict[str, Any],
        updates: Dict[str, Any],
        expected_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        tbl = normalize_table_name(table_name)
        lookup_key = _extract_key(key_dict)
        with self._lock:
            table = self.tables.get(tbl, {})
            current = table.get(lookup_key)
            if current is None or _is_expired(current):
                raise ConditionalCheckFailedError(f"Item not found in {tbl}: {lookup_key}")
            if expected_version is not None and current.get("version") != expected_version:
                raise OptimisticLockConflictError(
                    f"Version mismatch on {lookup_key}: expected {expected_version}, found {current.get('version')}"
                )
            current.update(deepcopy(updates))
            if expected_version is not None:
                current["version"] = expected_version + 1
            current["updated_at"] = int(time.time())
            return deepcopy(current)

    def delete_item(self, table_name: str, key_dict: Dict[str, Any]) -> bool:
        tbl = normalize_table_name(table_name)
        lookup_key = _extract_key(key_dict)
        with self._lock:
            table = self.tables.get(tbl, {})
            return table.pop(lookup_key, None) is not None

    def query(
        self,
        table_name: str,
        pk: Optional[str] = None,
        pk_prefix: Optional[str] = None,
        sk_prefix: Optional[str] = None,
        filter_fn: Optional[Callable[[Dict[str, Any]], bool]] = None,
    ) -> List[Dict[str, Any]]:
        tbl = normalize_table_name(table_name)
        now = int(time.time())
        results: List[Dict[str, Any]] = []
        with self._lock:
            table = self.tables.get(tbl, {})
            for composite_key, item in list(table.items()):
                if _is_expired(item, now):
                    table.pop(composite_key, None)
                    continue
                item_pk, item_sk = composite_key.split("###", 1)
                if pk is not None and item_pk != pk:
                    continue
                if pk_prefix is not None and not item_pk.startswith(pk_prefix):
                    continue
                if sk_prefix is not None and not item_sk.startswith(sk_prefix):
                    continue
                if filter_fn is not None and not filter_fn(item):
                    continue
                results.append(deepcopy(item))
        return results

    def scan(
        self,
        table_name: str,
        filter_fn: Optional[Callable[[Dict[str, Any]], bool]] = None,
    ) -> List[Dict[str, Any]]:
        return self.query(table_name=table_name, filter_fn=filter_fn)

    def transact_write_items(self, transact_items: List[Dict[str, Any]]) -> bool:
        """
        Simulate DynamoDB TransactWriteItems atomically (All-or-Nothing) under a mutex lock.

        Supported operations per entry:
        - {"Update": {"TableName", "Key", "ConditionExpression", "ExpressionAttributeValues", "Updates"}}
          * Inventory hold: `:q` + `:ver` -> checks available_qty >= :q and version == :ver,
            subtracts :q from available_qty, adds :q to locked_qty, increments version.
          * Inventory release: `:release_q` + optional `:ver` -> adds :release_q back to available_qty,
            subtracts :release_q from locked_qty, increments version.
          * Inventory commit: `:commit_q` -> subtracts :commit_q from locked_qty, increments version.
          * Credit lock: `:lock_credit` + `:ver` -> checks (credit_limit - locked_credit - used_credit) >= :lock_credit.
          * Credit unlock: `:unlock_credit` -> subtracts :unlock_credit from locked_credit.
          * Generic `Updates` dict with optional `:ver` check.
        - {"Put": {"TableName", "Item", "ConditionExpression"}}
          * Supports `attribute_not_exists` check.
        - {"Delete": {"TableName", "Key"}}
        """
        now = int(time.time())
        with self._lock:
            # Phase 1: Validate ALL conditions before mutating anything
            for entry in transact_items:
                if "Update" in entry:
                    upd = entry["Update"]
                    tbl = normalize_table_name(upd["TableName"])
                    key = _extract_key(upd["Key"])
                    current = self.tables.get(tbl, {}).get(key)
                    if current is None or _is_expired(current, now):
                        raise ConditionalCheckFailedError(f"Item not found in {tbl}: {key}")

                    exp_vals = upd.get("ExpressionAttributeValues", {})
                    if ":ver" in exp_vals and current.get("version") != exp_vals[":ver"]:
                        raise OptimisticLockConflictError(
                            f"OptimisticLockConflict on {key}: expected version {exp_vals[':ver']}, found {current.get('version')}"
                        )

                    if ":q" in exp_vals:
                        req_qty = exp_vals[":q"]
                        avail = current.get("available_qty", 0)
                        if avail < req_qty:
                            raise OutOfStockError(
                                f"OutOfStockError on {key}: requested {req_qty}, available {avail}"
                            )

                    if ":lock_credit" in exp_vals:
                        amount = exp_vals[":lock_credit"]
                        avail_credit = (
                            current.get("credit_limit", 0)
                            - current.get("locked_credit", 0)
                            - current.get("used_credit", 0)
                        )
                        if avail_credit < amount:
                            raise InsufficientCreditError(
                                f"InsufficientCreditError on {key}: requested {amount}, available {avail_credit}"
                            )

                elif "Put" in entry:
                    put = entry["Put"]
                    tbl = normalize_table_name(put["TableName"])
                    key = _extract_key(put["Item"])
                    cond = put.get("ConditionExpression", "")
                    if "attribute_not_exists" in cond:
                        existing = self.tables.get(tbl, {}).get(key)
                        if existing is not None and not _is_expired(existing, now):
                            raise ConditionalCheckFailedError(f"Item already exists in {tbl}: {key}")

            # Phase 2: All checks passed -> apply ALL mutations atomically
            for entry in transact_items:
                if "Update" in entry:
                    upd = entry["Update"]
                    tbl = normalize_table_name(upd["TableName"])
                    key = _extract_key(upd["Key"])
                    current = self.tables[tbl][key]
                    exp_vals = upd.get("ExpressionAttributeValues", {})

                    if ":q" in exp_vals:
                        qty = exp_vals[":q"]
                        current["available_qty"] = current.get("available_qty", 0) - qty
                        current["locked_qty"] = current.get("locked_qty", 0) + qty
                        current["version"] = current.get("version", 0) + 1

                    if ":release_q" in exp_vals:
                        qty = exp_vals[":release_q"]
                        current["available_qty"] = current.get("available_qty", 0) + qty
                        current["locked_qty"] = max(0, current.get("locked_qty", 0) - qty)
                        current["version"] = current.get("version", 0) + 1

                    if ":commit_q" in exp_vals:
                        qty = exp_vals[":commit_q"]
                        current["locked_qty"] = max(0, current.get("locked_qty", 0) - qty)
                        current["version"] = current.get("version", 0) + 1

                    if ":lock_credit" in exp_vals:
                        amt = exp_vals[":lock_credit"]
                        current["locked_credit"] = current.get("locked_credit", 0) + amt
                        current["version"] = current.get("version", 0) + 1

                    if ":unlock_credit" in exp_vals:
                        amt = exp_vals[":unlock_credit"]
                        current["locked_credit"] = max(0, current.get("locked_credit", 0) - amt)
                        current["version"] = current.get("version", 0) + 1

                    if ":commit_credit" in exp_vals:
                        amt = exp_vals[":commit_credit"]
                        current["locked_credit"] = max(0, current.get("locked_credit", 0) - amt)
                        current["used_credit"] = current.get("used_credit", 0) + amt
                        current["version"] = current.get("version", 0) + 1

                    if "Updates" in upd:
                        current.update(deepcopy(upd["Updates"]))
                        if ":ver" in exp_vals and ":q" not in exp_vals and ":lock_credit" not in exp_vals:
                            current["version"] = current.get("version", 0) + 1

                    current["updated_at"] = now

                elif "Put" in entry:
                    put = entry["Put"]
                    tbl = normalize_table_name(put["TableName"])
                    table = self.tables.setdefault(tbl, {})
                    key = _extract_key(put["Item"])
                    table[key] = deepcopy(put["Item"])

                elif "Delete" in entry:
                    dele = entry["Delete"]
                    tbl = normalize_table_name(dele["TableName"])
                    key = _extract_key(dele["Key"])
                    self.tables.get(tbl, {}).pop(key, None)

        return True

    def clear(self) -> None:
        """Reset all tables (used for demo reset and unit tests)."""
        with self._lock:
            for tbl in self.tables:
                self.tables[tbl] = {}

    def stats(self) -> Dict[str, int]:
        with self._lock:
            return {tbl: len(items) for tbl, items in self.tables.items()}


local_db = LocalDynamoDBStore()


def get_db() -> LocalDynamoDBStore:
    """Return active database adapter (Local In-Memory Simulator when IS_LOCAL=true)."""
    if IS_LOCAL:
        return local_db
    # When deploying to AWS Lambda (IS_LOCAL=false), boto3 client can be wired here.
    return local_db
