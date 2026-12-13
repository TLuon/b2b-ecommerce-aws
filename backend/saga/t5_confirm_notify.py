"""
Saga T5 — ConfirmOrderAndNotify
Final forward step:
1. Updates `B2B_Orders` status -> `CONFIRMED`
2. Commits `Inventory_Reservations` (`HELD` -> `COMMITTED`) & clears `locked_qty`
3. If NET30, moves `locked_credit` -> `used_credit`
4. Emits real-time bell notifications in `Shop_Notifications` for every shop in the order
5. Publishes `officehub.order.confirmed` event (Integration Contract #2 for Person B's EventBridge)
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional

from backend.common.db import LocalDynamoDBStore, get_db


def handler(
    event: Dict[str, Any],
    context: Any = None,
    db: Optional[LocalDynamoDBStore] = None,
    eventbridge_publisher: Optional[Callable[[str, Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    store = db or get_db()
    now = int(time.time())
    order_id = event["orderId"]
    validated = event["validate"]["validated"]
    company_id = validated["companyId"]
    payment_method = validated["paymentMethod"]

    # 1. Commit active inventory reservations (TTL-safe filter per 05-saga-asl.md)
    holds = store.query("Inventory_Reservations", pk=f"ORDER#{order_id}", sk_prefix="HOLD#")
    active_holds = [h for h in holds if h.get("status") == "HELD" and int(h.get("expires_at", 0)) > now]

    if active_holds:
        commit_tx: List[Dict[str, Any]] = []
        for h in active_holds:
            commit_tx.append(
                {
                    "Update": {
                        "TableName": "Inventory_Stock",
                        "Key": {
                            "pk": f"SKU#{h['shop_id']}#{h['sku_code']}",
                            "sk": f"WAREHOUSE#{h['warehouse_id']}",
                        },
                        "ExpressionAttributeValues": {":commit_q": int(h["qty"])},
                    }
                }
            )
            commit_tx.append(
                {
                    "Update": {
                        "TableName": "Inventory_Reservations",
                        "Key": {"pk": h["pk"], "sk": h["sk"]},
                        "Updates": {"status": "COMMITTED", "committed_at": now},
                    }
                }
            )
        store.transact_write_items(commit_tx)

    # 2. If NET30, commit locked_credit -> used_credit
    if payment_method == "NET30":
        store.transact_write_items(
            [
                {
                    "Update": {
                        "TableName": "B2B_Companies",
                        "Key": {"pk": f"COMP#{company_id}", "sk": "PROFILE"},
                        "ExpressionAttributeValues": {":commit_credit": int(validated["grandTotal"])},
                    }
                }
            ]
        )

    # 3. Mark order CONFIRMED
    store.update_item(
        "B2B_Orders",
        {"pk": f"ORDER#{order_id}", "sk": "META"},
        {"order_status": "CONFIRMED", "confirmed_at": now},
    )

    # 4. Ring real-time bell notifications for every participating shop
    notification_ids: List[str] = []
    for grp in validated["shopGroups"]:
        shop_id = grp["shopId"]
        notif_sk = f"NOTIF#{now}#{order_id}"
        notif_id = f"{shop_id}:{order_id}"
        notification_ids.append(notif_id)
        store.put_item(
            "Shop_Notifications",
            {
                "pk": f"SHOP#{shop_id}",
                "sk": notif_sk,
                "notification_id": notif_id,
                "shop_id": shop_id,
                "order_id": order_id,
                "company_id": company_id,
                "company_name": validated["companyName"],
                "item_count": len(grp["items"]),
                "shop_total": grp["total"],
                "title": f"Đơn hàng mới {order_id} từ {validated['companyName']}",
                "message": (
                    f"Bạn có đơn hàng mới gồm {len(grp['items'])} dòng hàng, "
                    f"tổng giá trị {grp['total']:,}đ (đã gồm VAT)."
                ),
                "is_read": False,
                "created_at": now,
            },
        )

    # 5. Integration Contract #2: Emit `officehub.order.confirmed` to EventBridge
    event_payload = {
        "orderId": order_id,
        "companyId": company_id,
        "shopIds": validated["shopIds"],
        "totalAmount": validated["grandTotal"],
        "paymentMethod": payment_method,
        "confirmedAt": now,
    }
    if eventbridge_publisher is not None:
        eventbridge_publisher("officehub.order.confirmed", event_payload)

    return {
        "orderId": order_id,
        "status": "CONFIRMED",
        "notificationsSent": len(notification_ids),
        "eventPublished": "officehub.order.confirmed",
        "eventPayload": event_payload,
    }
