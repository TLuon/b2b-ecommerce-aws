"""
Saga Execution Logger writing structured trace events to `oh-dev-Saga_Execution_Logs`.
Powers the Saga Inspector UI and CloudWatch-style JSON logging.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from backend.common.db import LocalDynamoDBStore, get_db


def log_saga_step(
    saga_id: str,
    order_id: str,
    seq: int,
    step_name: str,
    status: str,
    detail: Optional[Dict[str, Any]] = None,
    error: Optional[Dict[str, Any]] = None,
    duration_ms: Optional[int] = None,
    db: Optional[LocalDynamoDBStore] = None,
) -> Dict[str, Any]:
    """
    Record a step transition in `Saga_Execution_Logs`.
    status: STARTED | SUCCEEDED | WAITING | FAILED | COMPENSATED | MANUAL_RECOVERY
    """
    store = db or get_db()
    now = int(time.time())
    record = {
        "pk": f"SAGA#{saga_id}",
        "sk": f"STEP#{seq:02d}#{step_name}",
        "saga_id": saga_id,
        "order_id": order_id,
        "seq": seq,
        "step_name": step_name,
        "status": status,
        "detail": detail or {},
        "error": error,
        "duration_ms": duration_ms if duration_ms is not None else 0,
        "timestamp": now,
    }
    return store.put_item("Saga_Execution_Logs", record)


def get_saga_trace_by_order(
    order_id: str,
    db: Optional[LocalDynamoDBStore] = None,
) -> List[Dict[str, Any]]:
    """Retrieve chronological execution trace for an order (Saga Inspector)."""
    store = db or get_db()
    logs = store.scan(
        "Saga_Execution_Logs",
        filter_fn=lambda item: item.get("order_id") == order_id,
    )
    logs.sort(key=lambda x: (int(x.get("seq", 0)), int(x.get("timestamp", 0))))
    return logs
