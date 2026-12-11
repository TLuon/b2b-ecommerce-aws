"""
Idempotency manager backed by `oh-dev-Idempotency_Records` with TTL.
Implements AWS Lambda Powertools idempotency state machine:
  - Missing -> insert IN_PROGRESS (atomic attribute_not_exists) -> run -> COMPLETED
  - COMPLETED -> immediately return cached response (no duplicate side effects)
  - IN_PROGRESS (unexpired) -> raise IdempotencyAlreadyInProgressError
  - IN_PROGRESS (expired) -> allow retry
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, Optional

from backend.common.db import ConditionalCheckFailedError, LocalDynamoDBStore, get_db


class IdempotencyAlreadyInProgressError(Exception):
    """Raised when another request with the same Idempotency-Key is currently executing."""


def run_idempotent(
    idempotency_key: str,
    sort_key: str,
    fn: Callable[[], Dict[str, Any]],
    ttl_seconds: int = 3600,
    in_progress_expiry_seconds: int = 60,
    db: Optional[LocalDynamoDBStore] = None,
) -> Dict[str, Any]:
    """Execute `fn` at-most-once for `(idempotency_key, sort_key)`."""
    store = db or get_db()
    now = int(time.time())
    key_dict = {"id": idempotency_key, "sort_key": sort_key}

    existing = store.get_item("Idempotency_Records", key_dict)
    if existing is not None:
        status = existing.get("status")
        if status == "COMPLETED":
            result = dict(existing.get("data", {}))
            result["idempotentReplay"] = True
            return result
        if status == "IN_PROGRESS" and int(existing.get("in_progress_expiration", 0)) > now:
            raise IdempotencyAlreadyInProgressError(
                f"Request with Idempotency-Key '{idempotency_key}' is already in progress."
            )
        # Expired IN_PROGRESS record -> remove so we can retry cleanly
        store.delete_item("Idempotency_Records", key_dict)

    record = {
        "id": idempotency_key,
        "sort_key": sort_key,
        "status": "IN_PROGRESS",
        "in_progress_expiration": now + in_progress_expiry_seconds,
        "expiration": now + ttl_seconds,
        "created_at": now,
    }
    try:
        store.put_item("Idempotency_Records", record, condition_not_exists=True)
    except ConditionalCheckFailedError:
        # Race condition: another thread inserted between get_item and put_item
        raced = store.get_item("Idempotency_Records", key_dict)
        if raced and raced.get("status") == "COMPLETED":
            result = dict(raced.get("data", {}))
            result["idempotentReplay"] = True
            return result
        raise IdempotencyAlreadyInProgressError(
            f"Concurrent request detected for Idempotency-Key '{idempotency_key}'."
        )

    try:
        output = fn()
    except Exception:
        # Remove IN_PROGRESS lock on unexpected exception so client can retry safely
        store.delete_item("Idempotency_Records", key_dict)
        raise

    store.put_item(
        "Idempotency_Records",
        {
            "id": idempotency_key,
            "sort_key": sort_key,
            "status": "COMPLETED",
            "data": output,
            "expiration": int(time.time()) + ttl_seconds,
            "completed_at": int(time.time()),
        },
    )
    return output
