"""Buyer Profile (Shipping Addresses & VAT Invoice Info), Buyer Notifications & KPI Dashboards (Phase B3).

Endpoints:
- GET    /api/v1/profile/addresses
- POST   /api/v1/profile/addresses
- PUT    /api/v1/profile/addresses/{address_id}
- DELETE /api/v1/profile/addresses/{address_id}
- GET    /api/v1/profile/invoice-info
- PUT    /api/v1/profile/invoice-info
- GET    /api/v1/notifications
- PATCH  /api/v1/notifications/{notif_id}/read
- PATCH  /api/v1/notifications/read-all
- GET    /api/v1/admin/dashboard/summary
- GET    /api/v1/seller/dashboard/summary
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, Role, get_current_user, require_roles
from backend.common.errors import ForbiddenError, NotFoundError
from backend.common.pagination import paginate_list
from backend.database.client import BaseDatabaseClient, get_db

router = APIRouter(prefix="/api/v1", tags=["Profile, Notifications & Dashboards"])


# ----------------------------------------------------------------------
# Shared Helper: Push Buyer Notification
# ----------------------------------------------------------------------
def push_buyer_notification(
    company_id: str,
    *,
    title: str,
    message: str,
    notif_type: str = "SYSTEM",
    ref_id: str | None = None,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any] | None:
    """Emit a real-time notification into `Buyer_Notifications` for a buyer company."""
    if not company_id or company_id == "PLATFORM":
        return None
    client = db or get_db()
    now = int(time.time())
    ts_ms = int(time.time() * 1000)
    notif_id = f"BNTF-{uuid.uuid4().hex[:8].upper()}"
    item = {
        "pk": f"COMP#{company_id}",
        "sk": f"NOTIF#{ts_ms}#{notif_id}",
        "notification_id": notif_id,
        "company_id": company_id,
        "notif_type": notif_type,
        "ref_id": ref_id,
        "title": title,
        "message": message,
        "is_read": False,
        "created_at": now,
    }
    client.put_item("Buyer_Notifications", item)
    return item


# ----------------------------------------------------------------------
# Request Models
# ----------------------------------------------------------------------
class AddressPayload(BaseModel):
    label: str = Field(min_length=2)
    recipientName: str = Field(min_length=2)
    phone: str = Field(default="")
    addressLine: str = Field(min_length=4)
    isDefault: bool = False


class InvoiceInfoPayload(BaseModel):
    companyName: str = Field(min_length=2)
    taxCode: str = Field(min_length=5)
    taxAddress: str = Field(default="")
    invoiceEmail: str = Field(min_length=3)


# ----------------------------------------------------------------------
# Shipping Address Book & VAT Invoice Info (/profile)
# ----------------------------------------------------------------------
@router.get("/profile/addresses")
def api_list_addresses(
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    db = get_db()
    rows = db.query("Company_Addresses", f"COMP#{user.company_id}", sk_prefix="ADDR#")
    rows.sort(key=lambda r: (not bool(r.get("is_default", False)), -int(r.get("created_at", 0))))
    return {"companyId": user.company_id, "addresses": rows, "count": len(rows)}


@router.post("/profile/addresses", status_code=status.HTTP_201_CREATED)
def api_create_address(
    payload: AddressPayload,
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    db = get_db()
    now = int(time.time())
    existing = db.query("Company_Addresses", f"COMP#{user.company_id}", sk_prefix="ADDR#")
    make_default = payload.isDefault or len(existing) == 0

    if make_default:
        for old in existing:
            if old.get("is_default"):
                old["is_default"] = False
                db.put_item("Company_Addresses", old)

    addr_id = f"ADDR-{uuid.uuid4().hex[:6].upper()}"
    item = {
        "pk": f"COMP#{user.company_id}",
        "sk": f"ADDR#{addr_id}",
        "address_id": addr_id,
        "company_id": user.company_id,
        "label": payload.label.strip(),
        "recipient_name": payload.recipientName.strip(),
        "phone": payload.phone.strip(),
        "address_line": payload.addressLine.strip(),
        "is_default": make_default,
        "created_at": now,
    }
    db.put_item("Company_Addresses", item)
    return {"address": item}


@router.put("/profile/addresses/{address_id}")
def api_update_address(
    address_id: str,
    payload: AddressPayload,
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    db = get_db()
    target = db.get_item("Company_Addresses", f"COMP#{user.company_id}", f"ADDR#{address_id}")
    if target is None:
        raise NotFoundError(f"Không tìm thấy địa chỉ '{address_id}'.")

    if payload.isDefault:
        for old in db.query("Company_Addresses", f"COMP#{user.company_id}", sk_prefix="ADDR#"):
            if old.get("address_id") != address_id and old.get("is_default"):
                old["is_default"] = False
                db.put_item("Company_Addresses", old)

    target.update(
        {
            "label": payload.label.strip(),
            "recipient_name": payload.recipientName.strip(),
            "phone": payload.phone.strip(),
            "address_line": payload.addressLine.strip(),
            "is_default": payload.isDefault,
            "updated_at": int(time.time()),
        }
    )
    db.put_item("Company_Addresses", target)
    return {"address": target}


@router.delete("/profile/addresses/{address_id}")
def api_delete_address(
    address_id: str,
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    db = get_db()
    existing = db.get_item("Company_Addresses", f"COMP#{user.company_id}", f"ADDR#{address_id}")
    if existing is None:
        raise NotFoundError(f"Không tìm thấy địa chỉ '{address_id}'.")
    db.delete_item("Company_Addresses", f"COMP#{user.company_id}", f"ADDR#{address_id}")
    return {"ok": True, "addressId": address_id}


@router.get("/profile/invoice-info")
def api_get_invoice_info(
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    db = get_db()
    rec = db.get_item("Company_Addresses", f"COMP#{user.company_id}", "INVOICE_INFO")
    if rec is None:
        comp = db.get_item("B2B_Companies", f"COMP#{user.company_id}", "PROFILE") or {}
        rec = {
            "company_id": user.company_id,
            "company_name": comp.get("company_name") or comp.get("name") or user.company_name,
            "tax_code": comp.get("tax_code") or "",
            "tax_address": comp.get("address") or "",
            "invoice_email": user.email or "",
        }
    return {"invoiceInfo": rec}


@router.put("/profile/invoice-info")
def api_update_invoice_info(
    payload: InvoiceInfoPayload,
    user: CurrentUser = Depends(
        require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)
    ),
) -> dict[str, Any]:
    db = get_db()
    item = {
        "pk": f"COMP#{user.company_id}",
        "sk": "INVOICE_INFO",
        "company_id": user.company_id,
        "company_name": payload.companyName.strip(),
        "tax_code": payload.taxCode.strip(),
        "tax_address": payload.taxAddress.strip(),
        "invoice_email": payload.invoiceEmail.strip().lower(),
        "updated_at": int(time.time()),
    }
    db.put_item("Company_Addresses", item)
    return {"invoiceInfo": item}


# ----------------------------------------------------------------------
# Buyer Notifications Bell (/notifications)
# ----------------------------------------------------------------------
@router.get("/notifications")
def api_list_buyer_notifications(
    unreadOnly: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=10, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    rows = db.query(
        "Buyer_Notifications",
        f"COMP#{user.company_id}",
        sk_prefix="NOTIF#",
        ascending=False,
    )
    unread_count = sum(1 for r in rows if not r.get("is_read"))
    filtered = [r for r in rows if not r.get("is_read")] if unreadOnly else rows
    paged = paginate_list(filtered, page=page, page_size=pageSize)
    return {
        "companyId": user.company_id,
        "unreadCount": unread_count,
        "notifications": paged["items"],
        "items": paged["items"],
        "pagination": paged["pagination"],
    }


@router.patch("/notifications/read-all")
def api_read_all_buyer_notifications(
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    rows = db.query("Buyer_Notifications", f"COMP#{user.company_id}", sk_prefix="NOTIF#")
    updated = 0
    for r in rows:
        if not r.get("is_read"):
            r["is_read"] = True
            db.put_item("Buyer_Notifications", r)
            updated += 1
    return {"ok": True, "markedCount": updated, "unreadCount": 0}


@router.patch("/notifications/{notif_id}/read")
def api_read_one_buyer_notification(
    notif_id: str,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    db = get_db()
    rows = db.query("Buyer_Notifications", f"COMP#{user.company_id}", sk_prefix="NOTIF#")
    target = next((r for r in rows if r.get("notification_id") == notif_id), None)
    if target is None:
        raise NotFoundError(f"Không tìm thấy thông báo '{notif_id}'.")
    target["is_read"] = True
    db.put_item("Buyer_Notifications", target)
    unread_count = sum(1 for r in rows if not r.get("is_read"))
    return {"ok": True, "notification": target, "unreadCount": unread_count}


# ----------------------------------------------------------------------
# KPI Dashboard Summaries (Admin & Seller)
# ----------------------------------------------------------------------
@router.get("/admin/dashboard/summary")
def api_admin_dashboard_summary(
    _admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    db = get_db()
    orders = db.scan("B2B_Orders")
    companies = db.scan("B2B_Companies")
    shops = db.scan("Shops")
    products = db.scan("Products_Catalog")
    tickets = db.scan("Support_Tickets")
    settlements = db.scan("Shop_Settlements")

    valid_orders = [
        o
        for o in orders
        if str(o.get("order_status", "")) not in ("CANCELLED_COMPENSATED", "CANCELLED_BY_BUYER", "FAILED")
    ]
    total_gmv = sum(int(o.get("grand_total", o.get("total_amount", 0))) for o in valid_orders)
    confirmed_orders = sum(
        1 for o in orders if str(o.get("order_status", "")) in ("CONFIRMED", "CONFIRMED_FROM_TENDER", "DELIVERED")
    )
    total_commission = sum(
        int(s.get("commission_amount", s.get("commission_fee", 0))) for s in settlements
    )
    pending_payouts = [s for s in settlements if s.get("status") != "PAID_OUT"]
    open_disputes = [
        t
        for t in tickets
        if (str(t.get("pk", "")).startswith("TICKET#") or str(t.get("sk", "")).startswith("TICKET#"))
        and str(t.get("status", "")) not in ("RESOLVED_REFUNDED", "REJECTED", "CLOSED")
    ]

    return {
        "totalGmv": total_gmv,
        "totalCommission": total_commission,
        "totalOrders": len(orders),
        "confirmedOrders": confirmed_orders,
        "pendingKybCount": sum(1 for c in companies if c.get("kyb_status") == "PENDING_KYB"),
        "pendingShopsCount": sum(
            1 for s in shops if s.get("status") in ("PENDING_APPROVAL", "PENDING_REVIEW")
        ),
        "pendingProductsCount": sum(1 for p in products if p.get("approval_status") == "PENDING_REVIEW"),
        "openDisputesCount": len(open_disputes),
        "pendingPayoutCount": len(pending_payouts),
        "pendingPayoutAmount": sum(int(s.get("net_payout", 0)) for s in pending_payouts),
    }


@router.get("/seller/dashboard/summary")
def api_seller_dashboard_summary(
    user: CurrentUser = Depends(require_roles(Role.SHOP_OWNER)),
) -> dict[str, Any]:
    if not user.shop_id:
        raise ForbiddenError("Tài khoản chưa được gắn với gian hàng Shop nào.")

    db = get_db()
    sid = user.shop_id
    shop = db.get_item("Shops", f"SHOP#{sid}", "PROFILE") or {}
    shipments = [s for s in db.scan("B2B_Shipments_Invoices") if s.get("shop_id") == sid]
    settlements = db.query("Shop_Settlements", f"SHOP#{sid}", sk_prefix="SETTLE#")
    products = [p for p in db.scan("Products_Catalog") if p.get("shop_id") == sid]
    notifs = db.query("Shop_Notifications", f"SHOP#{sid}", sk_prefix="NOTIF#")

    pending_settlements = [s for s in settlements if s.get("status") != "PAID_OUT"]
    paid_settlements = [s for s in settlements if s.get("status") == "PAID_OUT"]

    return {
        "shopId": sid,
        "shopName": shop.get("shop_name") or shop.get("name") or sid,
        "shopStatus": shop.get("status") or "ACTIVE",
        "pendingOrdersCount": sum(1 for s in shipments if s.get("status") == "PACKING"),
        "inTransitOrdersCount": sum(1 for s in shipments if s.get("status") == "IN_TRANSIT"),
        "deliveredOrdersCount": sum(1 for s in shipments if s.get("status") == "DELIVERED"),
        "totalRevenue": sum(int(s.get("gross_amount", s.get("gross_total", 0))) for s in settlements),
        "pendingSettlementAmount": sum(int(s.get("net_payout", 0)) for s in pending_settlements),
        "paidOutAmount": sum(int(s.get("net_payout", 0)) for s in paid_settlements),
        "totalProductsCount": len(products),
        "pendingProductApprovalsCount": sum(1 for p in products if p.get("approval_status") == "PENDING_REVIEW"),
        "unreadNotificationsCount": sum(1 for n in notifs if not n.get("is_read")),
    }
