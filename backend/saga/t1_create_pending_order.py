"""
Saga T1 — CreatePendingOrder
Creates the parent order in `B2B_Orders` with semantic lock status `PENDING_SAGA`
and writes every line item (with `shop_id`) to `B2B_Order_Items`.
"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from backend.common.db import LocalDynamoDBStore, get_db


def handler(
    event: Dict[str, Any],
    context: Any = None,
    db: Optional[LocalDynamoDBStore] = None,
) -> Dict[str, Any]:
    store = db or get_db()
    now = int(time.time())

    order_id = event["orderId"]
    saga_id = event["sagaId"]
    validated = event["validate"]["validated"]

    order_record = {
        "pk": f"ORDER#{order_id}",
        "sk": "META",
        "order_id": order_id,
        "saga_id": saga_id,
        "saga_execution_arn": event.get(
            "sagaExecutionArn", f"arn:aws:states:ap-southeast-1:000000000000:execution:CheckoutSaga:{saga_id}"
        ),
        "company_id": validated["companyId"],
        "company_name": validated["companyName"],
        "user_id": event.get("userId", ""),
        "payment_method": validated["paymentMethod"],
        "shipping_address": event.get("shippingAddress", ""),
        "shop_ids": validated["shopIds"],
        "subtotal": validated["subtotal"],
        "vat_amount": validated["vatAmount"],
        "voucher_discount": validated.get("voucherDiscount", 0),
        "grand_total": validated["grandTotal"],
        "order_status": "PENDING_SAGA",
        "created_at": now,
        "updated_at": now,
    }
    store.put_item("B2B_Orders", order_record)

    for line in validated["items"]:
        store.put_item(
            "B2B_Order_Items",
            {
                "pk": f"ORDER#{order_id}",
                "sk": f"ITEM#{line['shopId']}#{line['skuCode']}",
                "order_id": order_id,
                "shop_id": line["shopId"],
                "shop_name": line["shopName"],
                "sku_code": line["skuCode"],
                "product_name": line["productName"],
                "warehouse_id": line["warehouseId"],
                "unit": line["unit"],
                "qty": line["qty"],
                "unit_price": line["unitPrice"],
                "price_source": line["priceSource"],
                "vat_rate": line["vatRate"],
                "line_subtotal": line["lineSubtotal"],
                "line_vat": line["lineVat"],
                "line_total": line["lineTotal"],
            },
        )

    return {
        "orderId": order_id,
        "status": "PENDING_SAGA",
        "itemCount": len(validated["items"]),
    }
