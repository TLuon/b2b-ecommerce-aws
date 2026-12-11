"""
Saga T4 — CreateShipmentOrders
Splits the parent multi-shop order into independent shipment records per shop
in `B2B_Shipments_Invoices` (initial status: `PACKING`).
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from backend.common.db import LocalDynamoDBStore, get_db
from backend.saga.errors import SimulatedShipError


def handler(
    event: Dict[str, Any],
    context: Any = None,
    db: Optional[LocalDynamoDBStore] = None,
    fault_injection: Optional[Dict[str, bool]] = None,
) -> Dict[str, Any]:
    if fault_injection and fault_injection.get("SHIPPING_FAIL"):
        raise SimulatedShipError("Chaos Engineering: Simulated shipment creation failure (SHIPPING_FAIL=true).")

    store = db or get_db()
    now = int(time.time())
    order_id = event["orderId"]
    validated = event["validate"]["validated"]
    shipping_address = event.get("shippingAddress", "")

    shipment_ids: List[str] = []
    suffix = order_id.replace("ORD-", "").replace("O-", "")

    for grp in validated["shopGroups"]:
        shop_id = grp["shopId"]
        short_shop = shop_id.replace("SHOP-", "")
        shipment_id = f"SHIP-{short_shop}-{suffix}"
        shipment_ids.append(shipment_id)

        store.put_item(
            "B2B_Shipments_Invoices",
            {
                "pk": f"ORDER#{order_id}",
                "sk": f"SHIP#{shop_id}#{shipment_id}",
                "order_id": order_id,
                "shop_id": shop_id,
                "shop_name": grp["shopName"],
                "shipment_id": shipment_id,
                "status": "PACKING",
                "items": grp["items"],
                "subtotal": grp["subtotal"],
                "vat_amount": grp["vatAmount"],
                "total_amount": grp["total"],
                "commission_rate": grp.get("commissionRate", 0.05),
                "shipping_address": shipping_address,
                "pod_image_url": None,
                "invoice_number": None,
                "invoice_pdf_url": None,
                "created_at": now,
                "updated_at": now,
            },
        )

    return {
        "orderId": order_id,
        "shipmentIds": shipment_ids,
        "shopCount": len(shipment_ids),
    }
