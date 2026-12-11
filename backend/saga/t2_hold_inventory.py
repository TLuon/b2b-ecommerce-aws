"""
Saga T2 — HoldInventoryItems
Atomically holds inventory across all shops using DynamoDB `TransactWriteItems`
with Optimistic Concurrency Control (`available_qty >= :q AND version = :ver`).

Per 05-saga-asl.md:
- Retries internally up to MAX_OCC_RETRIES when `OptimisticLockConflictError` occurs
  (re-reading latest version from DB).
- Raises `OutOfStockError` immediately if available_qty < qty.
- Creates TTL-enabled reservation records in `Inventory_Reservations` (expires in 15 min).
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from backend.common.db import (
    LocalDynamoDBStore,
    OptimisticLockConflictError,
    OutOfStockError,
    get_db,
)
from backend.saga.errors import (
    SagaOptimisticLockConflict,
    SagaOutOfStockError,
    SimulatedHoldError,
)

MAX_OCC_RETRIES = 5
RESERVATION_TTL_SECONDS = 900  # 15 minutes


def handler(
    event: Dict[str, Any],
    context: Any = None,
    db: Optional[LocalDynamoDBStore] = None,
    fault_injection: Optional[Dict[str, bool]] = None,
) -> Dict[str, Any]:
    if fault_injection and fault_injection.get("HOLD_FAIL"):
        raise SimulatedHoldError("Chaos Engineering: Simulated inventory hold failure (HOLD_FAIL=true).")

    store = db or get_db()
    order_id = event["orderId"]
    validated = event["validate"]["validated"]
    items = validated["items"]

    last_conflict: Optional[Exception] = None

    for attempt in range(1, MAX_OCC_RETRIES + 1):
        now = int(time.time())
        expires_at = now + RESERVATION_TTL_SECONDS
        transact_items: List[Dict[str, Any]] = []
        reservation_ids: List[str] = []

        for line in items:
            shop_id = line["shopId"]
            sku_code = line["skuCode"]
            wh_id = line["warehouseId"]
            qty = int(line["qty"])

            stock_key = {"pk": f"SKU#{shop_id}#{sku_code}", "sk": f"WAREHOUSE#{wh_id}"}
            stock = store.get_item("Inventory_Stock", stock_key)
            if not stock:
                raise SagaOutOfStockError(
                    f"Không tìm thấy dữ liệu tồn kho cho {sku_code} tại kho {wh_id}.",
                    {"skuCode": sku_code, "warehouseId": wh_id},
                )

            if int(stock.get("available_qty", 0)) < qty:
                raise SagaOutOfStockError(
                    f"Không đủ tồn kho cho {sku_code}: yêu cầu {qty}, khả dụng {stock.get('available_qty', 0)}.",
                    {
                        "skuCode": sku_code,
                        "shopId": shop_id,
                        "requested": qty,
                        "available": stock.get("available_qty", 0),
                    },
                )

            current_ver = int(stock["version"])
            hold_sk = f"HOLD#{shop_id}#{sku_code}"
            reservation_id = f"{order_id}:{shop_id}:{sku_code}"
            reservation_ids.append(reservation_id)

            transact_items.append(
                {
                    "Update": {
                        "TableName": "Inventory_Stock",
                        "Key": stock_key,
                        "ConditionExpression": "available_qty >= :q AND version = :ver",
                        "ExpressionAttributeValues": {":q": qty, ":ver": current_ver},
                    }
                }
            )
            transact_items.append(
                {
                    "Put": {
                        "TableName": "Inventory_Reservations",
                        "Item": {
                            "pk": f"ORDER#{order_id}",
                            "sk": hold_sk,
                            "reservation_id": reservation_id,
                            "order_id": order_id,
                            "shop_id": shop_id,
                            "sku_code": sku_code,
                            "warehouse_id": wh_id,
                            "qty": qty,
                            "status": "HELD",
                            "created_at": now,
                            "expires_at": expires_at,
                        },
                        "ConditionExpression": "attribute_not_exists(pk)",
                    }
                }
            )

        try:
            store.transact_write_items(transact_items)
            return {
                "orderId": order_id,
                "reservationIds": reservation_ids,
                "attempts": attempt,
                "expiresAt": expires_at,
            }
        except OutOfStockError as exc:
            raise SagaOutOfStockError(str(exc)) from exc
        except OptimisticLockConflictError as exc:
            last_conflict = exc
            # Retry by re-reading latest version on next loop iteration
            continue

    raise SagaOptimisticLockConflict(
        f"Xung đột khóa lạc quan (Optimistic Lock) sau {MAX_OCC_RETRIES} lần thử: {last_conflict}"
    )
