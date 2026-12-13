"""
Saga C1 — CancelOrder & MarkManualRecovery (Compensating Action for T1 + SQS DLQ fallback)
Sets final order status:
- `CANCELLED_OUT_OF_STOCK` when original error is OutOfStockError
- `CANCELLED_COMPENSATED` for all other compensated failures
- `MANUAL_RECOVERY_REQUIRED` + SQS DLQ message when compensation itself fails
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from backend.common.db import LocalDynamoDBStore, get_db

# Local in-memory SQS DLQ mirror (on AWS, Step Functions sends directly to SQS QueueUrl)
RECOVERY_DLQ: List[Dict[str, Any]] = []


def handler(
    event: Dict[str, Any],
    context: Any = None,
    db: Optional[LocalDynamoDBStore] = None,
) -> Dict[str, Any]:
    store = db or get_db()
    now = int(time.time())
    order_id = event["orderId"]
    err = event.get("error") or {}
    err_code = err.get("Error", "")

    final_status = (
        "CANCELLED_OUT_OF_STOCK"
        if err_code == "OutOfStockError"
        else "CANCELLED_COMPENSATED"
    )

    order_key = {"pk": f"ORDER#{order_id}", "sk": "META"}
    existing = store.get_item("B2B_Orders", order_key)
    if existing:
        store.update_item(
            "B2B_Orders",
            order_key,
            {
                "order_status": final_status,
                "failure_reason": err.get("Cause", err_code),
                "cancelled_at": now,
            },
        )

    return {
        "orderId": order_id,
        "status": final_status,
        "reason": err.get("Cause", err_code),
    }


def mark_manual_recovery(
    event: Dict[str, Any],
    comp_error: Dict[str, Any],
    db: Optional[LocalDynamoDBStore] = None,
) -> Dict[str, Any]:
    """Mark order as MANUAL_RECOVERY_REQUIRED and enqueue payload to Recovery DLQ."""
    store = db or get_db()
    now = int(time.time())
    order_id = event["orderId"]

    order_key = {"pk": f"ORDER#{order_id}", "sk": "META"}
    existing = store.get_item("B2B_Orders", order_key)
    if existing:
        store.update_item(
            "B2B_Orders",
            order_key,
            {
                "order_status": "MANUAL_RECOVERY_REQUIRED",
                "comp_error": comp_error,
                "updated_at": now,
            },
        )

    dlq_message = {
        "queue": "officehub-saga-recovery-dlq",
        "orderId": order_id,
        "sagaId": event.get("sagaId"),
        "originalError": event.get("error"),
        "compensationError": comp_error,
        "enqueuedAt": now,
    }
    RECOVERY_DLQ.append(dlq_message)
    return dlq_message
