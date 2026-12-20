"""Unified Database abstraction layer for OfficeHub B2B Enterprise.

Bridges Person A's PK/SK + `transact_write_items` API onto Person B's
Dual-Mode `backend.database.client.get_db()` (Local SQLite <-> AWS DynamoDB),
so Person A and Person B share a single persistent database store.
"""

from __future__ import annotations

import os
import threading
import time
from copy import deepcopy
from typing import Any, Callable, Dict, List, Optional, Tuple

from backend.database.client import get_db as get_unified_db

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
    "Buyer_Notifications",
    "Company_Addresses",
    "Wallet_Topups",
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


def _base_table_name(table_name: str) -> str:
    if table_name.startswith(TABLE_PREFIX):
        return table_name[len(TABLE_PREFIX) :]
    return table_name


def _is_expired(item: Dict[str, Any], now: Optional[int] = None) -> bool:
    current = now if now is not None else int(time.time())
    for field in TTL_FIELDS:
        val = item.get(field)
        if isinstance(val, (int, float)) and val > 0 and val <= current:
            return True
    return False


def _extract_pk_sk(record: Dict[str, Any]) -> Tuple[str, str]:
    pk = record.get("pk") or record.get("id") or record.get("orderId")
    if pk is None:
        raise ValueError(f"Missing primary key (pk/id/orderId) in record: {record}")
    sk = record.get("sk") or record.get("sort_key") or ""
    return str(pk), str(sk)


class LocalDynamoDBStore:
    """Thread-safe adapter over `backend.database.client.get_db()`."""

    _instance: Optional["LocalDynamoDBStore"] = None

    def __new__(cls) -> "LocalDynamoDBStore":
        if cls._instance is None:
            inst = super().__new__(cls)
            inst._lock = threading.RLock()
            cls._instance = inst
        return cls._instance

    def put_item(
        self,
        table_name: str,
        item: Dict[str, Any],
        condition_not_exists: bool = False,
    ) -> Dict[str, Any]:
        base_tbl = _base_table_name(table_name)
        pk, sk = _extract_pk_sk(item)
        with self._lock:
            db = get_unified_db()
            existing = db.get_item(base_tbl, pk, sk)
            if condition_not_exists and existing is not None and not _is_expired(existing):
                raise ConditionalCheckFailedError(f"Item already exists in {base_tbl}: {pk}###{sk}")
            stored = deepcopy(item)
            db.put_item(base_tbl, stored)
            return deepcopy(stored)

    def get_item(self, table_name: str, key_dict: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        base_tbl = _base_table_name(table_name)
        pk, sk = _extract_pk_sk(key_dict)
        with self._lock:
            db = get_unified_db()
            item = db.get_item(base_tbl, pk, sk)
            if item is None:
                return None
            if _is_expired(item):
                db.delete_item(base_tbl, pk, sk)
                return None
            return deepcopy(item)

    def update_item(
        self,
        table_name: str,
        key_dict: Dict[str, Any],
        updates: Dict[str, Any],
        expected_version: Optional[int] = None,
    ) -> Dict[str, Any]:
        base_tbl = _base_table_name(table_name)
        pk, sk = _extract_pk_sk(key_dict)
        with self._lock:
            db = get_unified_db()
            current = db.get_item(base_tbl, pk, sk)
            if current is None or _is_expired(current):
                raise ConditionalCheckFailedError(f"Item not found in {base_tbl}: {pk}###{sk}")
            if expected_version is not None and current.get("version") != expected_version:
                raise OptimisticLockConflictError(
                    f"Version mismatch on {pk}###{sk}: expected {expected_version}, found {current.get('version')}"
                )
            current.update(deepcopy(updates))
            if expected_version is not None:
                current["version"] = expected_version + 1
            current["updated_at"] = int(time.time())
            db.put_item(base_tbl, current)
            return deepcopy(current)

    def delete_item(self, table_name: str, key_dict: Dict[str, Any]) -> bool:
        base_tbl = _base_table_name(table_name)
        pk, sk = _extract_pk_sk(key_dict)
        with self._lock:
            return get_unified_db().delete_item(base_tbl, pk, sk)

    def query(
        self,
        table_name: str,
        pk: Optional[str] = None,
        pk_prefix: Optional[str] = None,
        sk_prefix: Optional[str] = None,
        filter_fn: Optional[Callable[[Dict[str, Any]], bool]] = None,
    ) -> List[Dict[str, Any]]:
        base_tbl = _base_table_name(table_name)
        now = int(time.time())
        results: List[Dict[str, Any]] = []
        with self._lock:
            db = get_unified_db()
            if pk is not None:
                raw_items = db.query(base_tbl, pk, sk_prefix=sk_prefix)
            else:
                raw_items = db.scan(base_tbl)

            for item in raw_items:
                item_pk, item_sk = _extract_pk_sk(item)
                if _is_expired(item, now):
                    db.delete_item(base_tbl, item_pk, item_sk)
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
        """Simulate DynamoDB TransactWriteItems atomically over the unified store."""
        now = int(time.time())
        with self._lock:
            db = get_unified_db()
            staged_updates: List[Tuple[str, Dict[str, Any]]] = []
            staged_puts: List[Tuple[str, Dict[str, Any]]] = []
            staged_deletes: List[Tuple[str, str, str]] = []

            # Phase 1: Validate ALL conditions before mutating anything
            for entry in transact_items:
                if "Update" in entry:
                    upd = entry["Update"]
                    base_tbl = _base_table_name(upd["TableName"])
                    pk, sk = _extract_pk_sk(upd["Key"])
                    current = db.get_item(base_tbl, pk, sk)
                    if current is None or _is_expired(current, now):
                        raise ConditionalCheckFailedError(f"Item not found in {base_tbl}: {pk}###{sk}")

                    exp_vals = upd.get("ExpressionAttributeValues", {})
                    if ":ver" in exp_vals and current.get("version") != exp_vals[":ver"]:
                        raise OptimisticLockConflictError(
                            f"OptimisticLockConflict on {pk}###{sk}: expected version {exp_vals[':ver']}, found {current.get('version')}"
                        )

                    if ":q" in exp_vals:
                        req_qty = exp_vals[":q"]
                        avail = current.get("available_qty", 0)
                        if avail < req_qty:
                            raise OutOfStockError(
                                f"OutOfStockError on {pk}###{sk}: requested {req_qty}, available {avail}"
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
                                f"InsufficientCreditError on {pk}###{sk}: requested {amount}, available {avail_credit}"
                            )

                    next_item = deepcopy(current)
                    if ":q" in exp_vals:
                        qty = exp_vals[":q"]
                        next_item["available_qty"] = next_item.get("available_qty", 0) - qty
                        next_item["locked_qty"] = next_item.get("locked_qty", 0) + qty
                        next_item["version"] = next_item.get("version", 0) + 1

                    if ":release_q" in exp_vals:
                        qty = exp_vals[":release_q"]
                        next_item["available_qty"] = next_item.get("available_qty", 0) + qty
                        next_item["locked_qty"] = max(0, next_item.get("locked_qty", 0) - qty)
                        next_item["version"] = next_item.get("version", 0) + 1

                    if ":commit_q" in exp_vals:
                        qty = exp_vals[":commit_q"]
                        next_item["locked_qty"] = max(0, next_item.get("locked_qty", 0) - qty)
                        next_item["version"] = next_item.get("version", 0) + 1

                    if ":lock_credit" in exp_vals:
                        amt = exp_vals[":lock_credit"]
                        next_item["locked_credit"] = next_item.get("locked_credit", 0) + amt
                        next_item["version"] = next_item.get("version", 0) + 1

                    if ":unlock_credit" in exp_vals:
                        amt = exp_vals[":unlock_credit"]
                        next_item["locked_credit"] = max(0, next_item.get("locked_credit", 0) - amt)
                        next_item["version"] = next_item.get("version", 0) + 1

                    if ":commit_credit" in exp_vals:
                        amt = exp_vals[":commit_credit"]
                        next_item["locked_credit"] = max(0, next_item.get("locked_credit", 0) - amt)
                        next_item["used_credit"] = next_item.get("used_credit", 0) + amt
                        next_item["version"] = next_item.get("version", 0) + 1

                    if "Updates" in upd:
                        next_item.update(deepcopy(upd["Updates"]))
                        if ":ver" in exp_vals and ":q" not in exp_vals and ":lock_credit" not in exp_vals:
                            next_item["version"] = next_item.get("version", 0) + 1

                    next_item["updated_at"] = now
                    staged_updates.append((base_tbl, next_item))

                elif "Put" in entry:
                    put = entry["Put"]
                    base_tbl = _base_table_name(put["TableName"])
                    pk, sk = _extract_pk_sk(put["Item"])
                    cond = put.get("ConditionExpression", "")
                    if "attribute_not_exists" in cond:
                        existing = db.get_item(base_tbl, pk, sk)
                        if existing is not None and not _is_expired(existing, now):
                            raise ConditionalCheckFailedError(f"Item already exists in {base_tbl}: {pk}###{sk}")
                    staged_puts.append((base_tbl, deepcopy(put["Item"])))

                elif "Delete" in entry:
                    dele = entry["Delete"]
                    base_tbl = _base_table_name(dele["TableName"])
                    pk, sk = _extract_pk_sk(dele["Key"])
                    staged_deletes.append((base_tbl, pk, sk))

            # Phase 2: All checks passed -> apply ALL mutations
            for base_tbl, item in staged_updates:
                db.put_item(base_tbl, item)
            for base_tbl, item in staged_puts:
                db.put_item(base_tbl, item)
            for base_tbl, pk, sk in staged_deletes:
                db.delete_item(base_tbl, pk, sk)

        return True

    def clear(self) -> None:
        """Reset all tables (used for demo reset and unit tests)."""
        with self._lock:
            get_unified_db().clear_all()

    def stats(self) -> Dict[str, int]:
        with self._lock:
            db = get_unified_db()
            return {normalize_table_name(tbl): db.count_items(tbl) for tbl in ALL_TABLES}


local_db = LocalDynamoDBStore()


def get_db() -> LocalDynamoDBStore:
    """Return unified database adapter backed by LocalSQLiteClient or AWS DynamoDBClient."""
    return local_db
