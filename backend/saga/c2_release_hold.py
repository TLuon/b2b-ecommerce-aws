"""
Saga C2 — ReleaseInventoryHold (Compensating Action for T2)
Idempotently releases all `HELD` reservations for an order across all 3 shops,
restoring `available_qty` and decrementing `locked_qty` atomically.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from backend.common.db import LocalDynamoDBStore, get_db


def handler(
    event: Dict[str, Any],
    context: Any = None,
    db: Optional[LocalDynamoDBStore] = None,
) -> Dict[str, Any]:
    store = db or get_db()
    now = int(time.time())
    order_id = event["orderId"]

    holds = store.query("Inventory_Reservations", pk=f"ORDER#{order_id}", sk_prefix="HOLD#")
    active_holds = [h for h in holds if h.get("status") == "HELD"]

    if not active_holds:
        return {"orderId": order_id, "releasedCount": 0, "status": "NOTHING_TO_RELEASE"}

    release_tx: List[Dict[str, Any]] = []
    released_skus: List[str] = []

    for h in active_holds:
        qty = int(h["qty"])
        released_skus.append(f"{h['shop_id']}:{h['sku_code']} (+{qty})")
        release_tx.append(
            {
                "Update": {
                    "TableName": "Inventory_Stock",
                    "Key": {
                        "pk": f"SKU#{h['shop_id']}#{h['sku_code']}",
                        "sk": f"WAREHOUSE#{h['warehouse_id']}",
                    },
                    "ExpressionAttributeValues": {":release_q": qty},
                }
            }
        )
        release_tx.append(
            {
                "Update": {
                    "TableName": "Inventory_Reservations",
                    "Key": {"pk": h["pk"], "sk": h["sk"]},
                    "Updates": {"status": "RELEASED", "released_at": now},
                }
            }
        )

    store.transact_write_items(release_tx)

    return {
        "orderId": order_id,
        "releasedCount": len(active_holds),
        "releasedSkus": released_skus,
        "status": "RELEASED",
    }
