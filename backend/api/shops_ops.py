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
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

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
    imageUrl: Optional[str] = None
    galleryUrls: List[str] = Field(default_factory=list)
    description: str = ""
    specs: Dict[str, Any] = Field(default_factory=dict)
    tieredPrices: List[Dict[str, Any]] = Field(default_factory=list)


class ShopProductUpdateRequest(BaseModel):
    name: Optional[str] = None
    unit: Optional[str] = None
    categoryId: Optional[str] = None
    basePrice: Optional[int] = None
    moq: Optional[int] = None
    orderIncrement: Optional[int] = None
    vatRate: Optional[float] = None
    imageUrl: Optional[str] = None
    galleryUrls: Optional[List[str]] = None
    description: Optional[str] = None
    specs: Optional[Dict[str, Any]] = None
    tieredPrices: Optional[List[Dict[str, Any]]] = None


class ShopRegisterRequest(BaseModel):
    shopId: Optional[str] = None
    name: str
    taxCode: str
    category: str = "Văn phòng phẩm"
    description: str = ""
    logoUrl: Optional[str] = None
    bannerUrl: Optional[str] = None
    warehouses: List[str] = Field(default_factory=lambda: ["WH-HCM"])


class ShopProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    logoUrl: Optional[str] = None
    bannerUrl: Optional[str] = None
    warehouses: Optional[List[str]] = None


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


@router.post("/shops/register", status_code=201)
def register_shop(req: ShopRegisterRequest):
    """Public/Seller self-registration for a new B2B Shop (starts as PENDING_REVIEW)."""
    from backend.api.flash_sales import invalidate_products_cache
    from backend.database.media_seed import enrich_shop_media

    db = get_db()
    now = int(time.time())
    sid = req.shopId or f"SHOP-{uuid.uuid4().hex[:6].upper()}"
    shop = enrich_shop_media(
        {
            "pk": f"SHOP#{sid}",
            "sk": "PROFILE",
            "shop_id": sid,
            "name": req.name,
            "shop_name": req.name,
            "tax_code": req.taxCode,
            "commission_rate": 0.05,
            "status": "PENDING_REVIEW",
            "warehouses": req.warehouses or ["WH-HCM"],
            "category": req.category,
            "description": req.description,
            "logo_url": req.logoUrl or "",
            "banner_url": req.bannerUrl or "",
            "created_at": now,
        }
    )
    # Override enrich_shop_media default ACTIVE -> PENDING_REVIEW for new registrations
    shop["status"] = "PENDING_REVIEW"
    db.put_item("Shops", shop)
    invalidate_products_cache()
    return {
        "shop": shop,
        "message": f"Đã gửi hồ sơ đăng ký gian hàng {sid}. Vui lòng chờ Platform Admin duyệt.",
    }


@router.get("/shops/{shop_id}/profile")
def get_shop_profile(shop_id: str):
    """Seller Center: view own shop profile (including PENDING_REVIEW / SUSPENDED)."""
    from backend.database.media_seed import enrich_shop_media

    db = get_db()
    shop = db.get_item("Shops", {"pk": f"SHOP#{shop_id}", "sk": "PROFILE"})
    if not shop:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy cửa hàng {shop_id}.")
    es = enrich_shop_media(shop)
    return {
        "shop": {
            **es,
            "shopId": es["shop_id"],
            "name": es.get("name") or es.get("shop_name") or shop_id,
            "logoUrl": es.get("logo_url"),
            "bannerUrl": es.get("banner_url"),
        }
    }


@router.put("/shops/{shop_id}/profile")
def update_shop_profile(shop_id: str, req: ShopProfileUpdateRequest):
    """Seller Center: update shop branding (logo, banner, description, warehouses)."""
    from backend.api.flash_sales import invalidate_products_cache
    from backend.database.media_seed import enrich_shop_media

    db = get_db()
    key = {"pk": f"SHOP#{shop_id}", "sk": "PROFILE"}
    shop = db.get_item("Shops", key)
    if not shop:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy cửa hàng {shop_id}.")

    updates: Dict[str, Any] = {"updated_at": int(time.time())}
    if req.name is not None:
        updates["name"] = req.name
        updates["shop_name"] = req.name
    if req.category is not None:
        updates["category"] = req.category
    if req.description is not None:
        updates["description"] = req.description
    if req.logoUrl is not None:
        updates["logo_url"] = req.logoUrl
    if req.bannerUrl is not None:
        updates["banner_url"] = req.bannerUrl
    if req.warehouses is not None:
        updates["warehouses"] = req.warehouses

    updated = enrich_shop_media(db.update_item("Shops", key, updates))
    invalidate_products_cache()
    return {
        "shop": {
            **updated,
            "shopId": updated["shop_id"],
            "name": updated.get("name") or updated.get("shop_name") or shop_id,
            "logoUrl": updated.get("logo_url"),
            "bannerUrl": updated.get("banner_url"),
        }
    }


@router.get("/shops/{shop_id}/products")
def list_shop_products(shop_id: str):
    """Seller Center: list all products of shop (including PENDING_REVIEW / REJECTED)."""
    from backend.database.media_seed import enrich_product_media

    db = get_db()
    prods = db.scan("Products_Catalog", filter_fn=lambda p: p.get("shop_id") == shop_id)
    results = []
    for raw in sorted(prods, key=lambda p: p.get("sku_code", "")):
        p = enrich_product_media(raw)
        wh = p.get("default_warehouse", "WH-HCM")
        stock = db.get_item(
            "Inventory_Stock",
            {"pk": f"SKU#{shop_id}#{p['sku_code']}", "sk": f"WAREHOUSE#{wh}"},
        )
        results.append(
            {
                "productId": p.get("product_id") or p["sku_code"],
                "skuCode": p["sku_code"],
                "shopId": shop_id,
                "categoryId": p.get("category_id"),
                "name": p["name"],
                "unit": p["unit"],
                "moq": p["moq"],
                "orderIncrement": p["order_increment"],
                "basePrice": p["base_price"],
                "vatRate": p.get("vat_rate", 0.10),
                "tieredPrices": p.get("tiered_prices", []),
                "defaultWarehouse": wh,
                "availableQty": int(stock["available_qty"]) if stock else 0,
                "lockedQty": int(stock["locked_qty"]) if stock else 0,
                "version": int(stock.get("version", 1)) if stock else 1,
                "imageUrl": p.get("image_url"),
                "galleryUrls": p.get("gallery_urls", []),
                "approvalStatus": p.get("approval_status", "APPROVED"),
                "rejectionReason": p.get("rejection_reason"),
                "description": p.get("description", ""),
                "specs": p.get("specs", {}),
            }
        )
    return {"shopId": shop_id, "products": results, "count": len(results)}


@router.post("/shops/{shop_id}/products", status_code=201)
def create_shop_product(shop_id: str, req: ShopProductCreateRequest):
    from backend.api.flash_sales import invalidate_products_cache
    from backend.database.media_seed import enrich_product_media

    db = get_db()
    now = int(time.time())
    product = enrich_product_media(
        {
            "pk": f"PROD#{req.skuCode}",
            "sk": f"SKU#{req.skuCode}",
            "product_id": req.skuCode,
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
            "tiered_prices": req.tieredPrices,
            "image_url": req.imageUrl or "",
            "gallery_urls": req.galleryUrls,
            "description": req.description,
            "specs": req.specs,
            "status": "ACTIVE",
            "approval_status": "PENDING_REVIEW",
            "created_at": now,
        }
    )
    product["approval_status"] = "PENDING_REVIEW"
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


@router.put("/shops/{shop_id}/products/{sku_code}")
def update_shop_product(shop_id: str, sku_code: str, req: ShopProductUpdateRequest):
    """Seller Center: edit a product SKU (resets approval_status to PENDING_REVIEW)."""
    from backend.api.flash_sales import invalidate_products_cache

    db = get_db()
    key = {"pk": f"PROD#{sku_code}", "sk": f"SKU#{sku_code}"}
    existing = db.get_item("Products_Catalog", key)
    if not existing:
        # Fallback for legacy sk="META" items if any
        key = {"pk": f"PROD#{sku_code}", "sk": "META"}
        existing = db.get_item("Products_Catalog", key)
    if not existing or existing.get("shop_id") != shop_id:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy sản phẩm {sku_code} của shop {shop_id}.")

    updates: Dict[str, Any] = {"updated_at": int(time.time()), "approval_status": "PENDING_REVIEW"}
    field_map = {
        "name": req.name,
        "unit": req.unit,
        "category_id": req.categoryId,
        "base_price": req.basePrice,
        "moq": req.moq,
        "order_increment": req.orderIncrement,
        "vat_rate": req.vatRate,
        "image_url": req.imageUrl,
        "gallery_urls": req.galleryUrls,
        "description": req.description,
        "specs": req.specs,
        "tiered_prices": req.tieredPrices,
    }
    for k, val in field_map.items():
        if val is not None:
            updates[k] = val

    updated = db.update_item("Products_Catalog", key, updates)
    invalidate_products_cache()
    return {"product": updated}


@router.get("/shops/{shop_id}/inventory")
def list_shop_inventory(shop_id: str):
    """Seller Center: list inventory stock rows for a shop."""
    db = get_db()
    prods = {p["sku_code"]: p for p in db.scan("Products_Catalog") if p.get("shop_id") == shop_id}
    rows = db.scan("Inventory_Stock", filter_fn=lambda r: r.get("shop_id") == shop_id)
    items = []
    for r in sorted(rows, key=lambda x: (x.get("sku_code", ""), x.get("warehouse_id", ""))):
        sku = r.get("sku_code", "")
        prod = prods.get(sku, {})
        items.append(
            {
                "skuCode": sku,
                "productName": prod.get("name", sku),
                "warehouseId": r.get("warehouse_id", "WH-HCM"),
                "availableQty": int(r.get("available_qty", 0)),
                "lockedQty": int(r.get("locked_qty", 0)),
                "version": int(r.get("version", 1)),
                "updatedAt": r.get("updated_at"),
            }
        )
    return {"shopId": shop_id, "inventory": items, "count": len(items)}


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
