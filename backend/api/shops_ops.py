"""
API Group 4: Seller Center Operations — Realtime Bell Notifications, Shipments, VAT Invoices & 5% Settlements.
Endpoints:
- GET   /api/v1/shops/{shop_id}/notifications
- PATCH /api/v1/shops/{shop_id}/notifications/{notif_id}/read
- GET   /api/v1/shops/{shop_id}/shipments
- PATCH /api/v1/shops/{shop_id}/shipments/{ship_id}/status
- POST  /api/v1/shops/{shop_id}/shipments/{ship_id}/deliver
- GET   /api/v1/shops/{shop_id}/settlements
"""

from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.common.db import get_db

router = APIRouter(prefix="/api/v1", tags=["Seller Operations & Settlements"])

VALID_TRANSITIONS = {
    "PACKING": {"IN_TRANSIT"},
    "IN_TRANSIT": {"DELIVERED"},
}


class ShipmentStatusUpdate(BaseModel):
    status: str


class DeliverShipmentRequest(BaseModel):
    podImageUrl: Optional[str] = None
    receiverName: Optional[str] = None


@router.get("/shops/{shop_id}/notifications")
def get_shop_notifications(shop_id: str, unreadOnly: bool = Query(default=False)):
    """Real-time bell notification feed for a shop."""
    db = get_db()
    notifs = db.query("Shop_Notifications", pk=f"SHOP#{shop_id}", sk_prefix="NOTIF#")
    notifs.sort(key=lambda n: int(n.get("created_at", 0)), reverse=True)
    unread_count = sum(1 for n in notifs if not n.get("is_read"))
    if unreadOnly:
        notifs = [n for n in notifs if not n.get("is_read")]
    return {
        "shopId": shop_id,
        "unreadCount": unread_count,
        "notifications": notifs,
    }


@router.patch("/shops/{shop_id}/notifications/{notif_id}/read")
def mark_notification_read(shop_id: str, notif_id: str):
    """Mark a shop notification as read."""
    db = get_db()
    notifs = db.query(
        "Shop_Notifications",
        pk=f"SHOP#{shop_id}",
        sk_prefix="NOTIF#",
        filter_fn=lambda n: n.get("notification_id") == notif_id,
    )
    if not notifs:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy thông báo {notif_id}.")
    target = notifs[0]
    updated = db.update_item(
        "Shop_Notifications",
        {"pk": target["pk"], "sk": target["sk"]},
        {"is_read": True, "read_at": int(time.time())},
    )
    return {"notification": updated}


@router.get("/shops/{shop_id}/shipments")
def list_shop_shipments(shop_id: str, status: Optional[str] = Query(default=None)):
    """List all shipment batches assigned to a specific shop."""
    db = get_db()
    shipments = db.scan(
        "B2B_Shipments_Invoices",
        filter_fn=lambda s: s.get("shop_id") == shop_id and (status is None or s.get("status") == status),
    )
    shipments.sort(key=lambda s: int(s.get("created_at", 0)), reverse=True)
    return {"shopId": shop_id, "shipments": shipments, "count": len(shipments)}


@router.patch("/shops/{shop_id}/shipments/{ship_id}/status")
def update_shipment_status(shop_id: str, ship_id: str, req: ShipmentStatusUpdate):
    """Transition a shop's shipment status (PACKING -> IN_TRANSIT)."""
    db = get_db()
    matches = db.scan(
        "B2B_Shipments_Invoices",
        filter_fn=lambda s: s.get("shop_id") == shop_id and s.get("shipment_id") == ship_id,
    )
    if not matches:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy lô giao {ship_id} của {shop_id}.")

    ship = matches[0]
    current_status = ship.get("status", "PACKING")
    target_status = req.status.upper()

    allowed = VALID_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Không thể chuyển trạng thái từ {current_status} sang {target_status}. Hợp lệ: {sorted(allowed)}",
        )

    updated = db.update_item(
        "B2B_Shipments_Invoices",
        {"pk": ship["pk"], "sk": ship["sk"]},
        {"status": target_status},
    )
    from backend.api.profile_notifications import push_buyer_notification

    buyer_comp_id = ship.get("company_id") or (
        db.get_item("B2B_Orders", {"pk": f"ORDER#{ship['order_id']}", "sk": "META"}) or {}
    ).get("company_id")
    if buyer_comp_id:
        push_buyer_notification(
            str(buyer_comp_id),
            title=f"Đơn hàng {ship['order_id']} đang được giao",
            message=f"Shop {shop_id} đã chuyển lô hàng {ship_id} sang trạng thái {target_status}.",
            notif_type="SHIPMENT_UPDATE",
            ref_id=str(ship["order_id"]),
        )
    return {"shipment": updated}


@router.post("/shops/{shop_id}/shipments/{ship_id}/deliver")
def deliver_shipment(shop_id: str, ship_id: str, req: DeliverShipmentRequest = DeliverShipmentRequest()):
    """
    Mark a shop's shipment as DELIVERED -> automatically:
    1. Generates shop-specific VAT Invoice (`HD-{SHORT_SHOP}-{YEAR}-{SEQ}`)
    2. Calculates platform commission (5% or shop's commission_rate) & creates `Shop_Settlements` record
    """
    db = get_db()
    matches = db.scan(
        "B2B_Shipments_Invoices",
        filter_fn=lambda s: s.get("shop_id") == shop_id and s.get("shipment_id") == ship_id,
    )
    if not matches:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy lô giao {ship_id} của {shop_id}.")

    ship = matches[0]
    if ship.get("status") == "DELIVERED":
        existing_settle = db.get_item(
            "Shop_Settlements",
            {"pk": f"SHOP#{shop_id}", "sk": f"SETTLE#{ship['order_id']}"},
        )
        return {"shipment": ship, "settlement": existing_settle, "idempotentReplay": True}

    if ship.get("status") not in ("PACKING", "IN_TRANSIT"):
        raise HTTPException(
            status_code=400,
            detail=f"Lô giao {ship_id} đang ở trạng thái {ship.get('status')}, không thể giao.",
        )

    now = int(time.time())
    short_shop = shop_id.replace("SHOP-", "")
    existing_invoices = db.scan(
        "B2B_Shipments_Invoices",
        filter_fn=lambda s: s.get("shop_id") == shop_id and s.get("invoice_number") is not None,
    )
    seq = len(existing_invoices) + 1
    invoice_number = f"HD-{short_shop}-{time.strftime('%Y')}-{seq:04d}"
    invoice_pdf_url = f"/invoices/{invoice_number}.pdf"

    updated_ship = db.update_item(
        "B2B_Shipments_Invoices",
        {"pk": ship["pk"], "sk": ship["sk"]},
        {
            "status": "DELIVERED",
            "pod_image_url": req.podImageUrl or f"/pod/{ship_id}.jpg",
            "receiver_name": req.receiverName or "Đại diện doanh nghiệp nhận hàng",
            "invoice_number": invoice_number,
            "invoice_pdf_url": invoice_pdf_url,
            "delivered_at": now,
        },
    )

    # Calculate settlement (commission on pre-VAT subtotal, net payout = total_amount - commission_fee)
    subtotal = int(ship["subtotal"])
    vat_amount = int(ship["vat_amount"])
    total_amount = int(ship["total_amount"])
    commission_rate = float(ship.get("commission_rate", 0.05))
    commission_fee = int(round(subtotal * commission_rate))
    net_payout = total_amount - commission_fee

    settlement = db.put_item(
        "Shop_Settlements",
        {
            "pk": f"SHOP#{shop_id}",
            "sk": f"SETTLE#{ship['order_id']}",
            "settlement_id": f"STL-{short_shop}-{ship['order_id']}",
            "shop_id": shop_id,
            "shop_name": ship.get("shop_name", shop_id),
            "order_id": ship["order_id"],
            "shipment_id": ship_id,
            "invoice_number": invoice_number,
            "subtotal": subtotal,
            "vat_amount": vat_amount,
            "gross_total": total_amount,
            "gross_amount": total_amount,
            "commission_rate": commission_rate,
            "commission_fee": commission_fee,
            "commission_amount": commission_fee,
            "dispute_deduction": 0,
            "net_payout": net_payout,
            "version": 1,
            "status": "READY",
            "created_at": now,
        },
    )

    from backend.api.profile_notifications import push_buyer_notification

    buyer_comp_id = ship.get("company_id") or (
        db.get_item("B2B_Orders", {"pk": f"ORDER#{ship['order_id']}", "sk": "META"}) or {}
    ).get("company_id")
    if buyer_comp_id:
        push_buyer_notification(
            str(buyer_comp_id),
            title=f"Đơn hàng {ship['order_id']} đã giao & xuất Hóa đơn VAT",
            message=f"Shop {shop_id} đã giao lô {ship_id} và phát hành hóa đơn {invoice_number}.",
            notif_type="ORDER_DELIVERED",
            ref_id=str(ship["order_id"]),
        )

    return {
        "shipment": updated_ship,
        "invoice": {
            "invoiceNumber": invoice_number,
            "invoicePdfUrl": invoice_pdf_url,
            "shopId": shop_id,
            "subtotal": subtotal,
            "vatAmount": vat_amount,
            "totalAmount": total_amount,
        },
        "settlement": settlement,
    }


@router.get("/shops/{shop_id}/settlements")
def get_shop_settlements(shop_id: str):
    """Get settlement ledger and net payout summary for a shop after platform commission."""
    db = get_db()
    rows = db.query("Shop_Settlements", pk=f"SHOP#{shop_id}", sk_prefix="SETTLE#")
    rows.sort(key=lambda r: int(r.get("created_at", 0)), reverse=True)
    return {
        "shopId": shop_id,
        "settlements": rows,
        "summary": {
            "orderCount": len(rows),
            "totalGross": sum(int(r.get("gross_amount", r.get("gross_total", 0))) for r in rows),
            "totalCommission": sum(int(r.get("commission_amount", r.get("commission_fee", 0))) for r in rows),
            "totalNetPayout": sum(int(r.get("net_payout", 0)) for r in rows),
        },
    }


# ------------------------------------------------------------------
# Remaining 04-api-spec.md Core Endpoints (KYB, Users, Shops, Inventory, Payment Webhook)
# ------------------------------------------------------------------


class CompanyKybRequest(BaseModel):
    companyId: str
    companyName: str
    taxCode: str
    address: Optional[str] = ""


class CompanyUserCreateRequest(BaseModel):
    userId: str
    fullName: str
    role: str = "REQUESTER"
    autoApproveLimit: Optional[int] = None


class ShopCreateRequest(BaseModel):
    shopId: str
    name: str
    taxCode: str
    commissionRate: float = 0.05
    category: str = "Văn phòng phẩm"
    description: str = ""


class ShopProductCreateRequest(BaseModel):
    skuCode: str
    name: str
    unit: str = "Cái"
    categoryId: str = "STATIONERY"
    basePrice: int
    moq: int = 1
    orderIncrement: int = 1
    vatRate: float = 0.10
    defaultWarehouse: str = "WH-HCM"
    initialQty: int = 0


class InventoryUpdateRequest(BaseModel):
    warehouseId: str = "WH-HCM"
    availableQty: int


class PaymentWebhookRequest(BaseModel):
    orderId: str
    gatewayRef: str
    status: str = "PAID"


@router.post("/companies/kyb", status_code=201)
def submit_company_kyb(req: CompanyKybRequest):
    db = get_db()
    now = int(time.time())
    item = {
        "pk": f"COMP#{req.companyId}",
        "sk": "PROFILE",
        "company_id": req.companyId,
        "name": req.companyName,
        "company_name": req.companyName,
        "tax_code": req.taxCode,
        "kyb_status": "PENDING_KYB",
        "credit_limit": 0,
        "locked_credit": 0,
        "used_credit": 0,
        "version": 1,
        "address": req.address or "",
        "created_at": now,
    }
    db.put_item("B2B_Companies", item)
    return {"company": item}


@router.post("/companies/{company_id}/users", status_code=201)
def create_company_user(company_id: str, req: CompanyUserCreateRequest):
    db = get_db()
    now = int(time.time())
    user = {
        "pk": f"COMP#{company_id}",
        "sk": f"USER#{req.userId}",
        "user_id": req.userId,
        "company_id": company_id,
        "cognito_sub": f"sub-{req.userId}",
        "full_name": req.fullName,
        "role": req.role,
        "auto_approve_limit": req.autoApproveLimit,
        "shop_id": None,
        "created_at": now,
    }
    db.put_item("B2B_Users", user)
    return {"user": user}


@router.post("/shops", status_code=201)
def create_shop(req: ShopCreateRequest):
    from backend.api.flash_sales import invalidate_products_cache

    db = get_db()
    now = int(time.time())
    shop = {
        "pk": f"SHOP#{req.shopId}",
        "sk": "PROFILE",
        "shop_id": req.shopId,
        "name": req.name,
        "shop_name": req.name,
        "tax_code": req.taxCode,
        "commission_rate": req.commissionRate,
        "status": "ACTIVE",
        "warehouses": ["WH-HCM"],
        "category": req.category,
        "description": req.description,
        "created_at": now,
    }
    db.put_item("Shops", shop)
    invalidate_products_cache()
    return {"shop": shop}


@router.post("/shops/{shop_id}/products", status_code=201)
def create_shop_product(shop_id: str, req: ShopProductCreateRequest):
    from backend.api.flash_sales import invalidate_products_cache

    db = get_db()
    now = int(time.time())
    product = {
        "pk": f"PROD#{req.skuCode}",
        "sk": "META",
        "product_id": f"P-{req.skuCode}",
        "sku_code": req.skuCode,
        "shop_id": shop_id,
        "category_id": req.categoryId,
        "name": req.name,
        "unit": req.unit,
        "moq": req.moq,
        "order_increment": req.orderIncrement,
        "base_price": req.basePrice,
        "vat_rate": req.vatRate,
        "default_warehouse": req.defaultWarehouse,
        "tiered_prices": [],
        "created_at": now,
    }
    db.put_item("Products_Catalog", product)
    db.put_item(
        "Inventory_Stock",
        {
            "pk": f"SKU#{shop_id}#{req.skuCode}",
            "sk": f"WAREHOUSE#{req.defaultWarehouse}",
            "sku_code": req.skuCode,
            "shop_id": shop_id,
            "warehouse_id": req.defaultWarehouse,
            "available_qty": req.initialQty,
            "locked_qty": 0,
            "version": 1,
            "updated_at": now,
        },
    )
    invalidate_products_cache()
    return {"product": product}


@router.put("/shops/{shop_id}/inventory/{sku_code}")
def update_shop_inventory(shop_id: str, sku_code: str, req: InventoryUpdateRequest):
    db = get_db()
    key = {"pk": f"SKU#{shop_id}#{sku_code}", "sk": f"WAREHOUSE#{req.warehouseId}"}
    current = db.get_item("Inventory_Stock", key)
    now = int(time.time())
    if current:
        updated = db.update_item(
            "Inventory_Stock",
            key,
            {"available_qty": req.availableQty},
            expected_version=int(current.get("version", 1)),
        )
    else:
        updated = db.put_item(
            "Inventory_Stock",
            {
                **key,
                "sku_code": sku_code,
                "shop_id": shop_id,
                "warehouse_id": req.warehouseId,
                "available_qty": req.availableQty,
                "locked_qty": 0,
                "version": 1,
                "updated_at": now,
            },
        )
    return {"inventory": updated}


@router.post("/webhooks/payment")
def handle_payment_webhook(req: PaymentWebhookRequest):
    from backend.saga.orchestrator import resume_after_vietqr_confirm

    if req.status.upper() != "PAID":
        return {"ok": True, "orderId": req.orderId, "status": req.status, "ignored": True}
    return resume_after_vietqr_confirm(order_id=req.orderId, gateway_ref=req.gatewayRef)
