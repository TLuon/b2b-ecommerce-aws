"""
API Group 3: Checkout Saga, VietQR Payment, Transfer Confirmation & Saga Inspector Trace.
Endpoints:
- POST /api/v1/orders/checkout
- GET  /api/v1/orders
- GET  /api/v1/orders/{order_id}
- GET  /api/v1/orders/{order_id}/vietqr
- POST /api/v1/orders/{order_id}/confirm-transfer
- GET  /api/v1/sagas/{order_id}/trace
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, Role, get_current_user
from backend.common.db import get_db
from backend.common.errors import AppError, ForbiddenError
from backend.common.idempotency import IdempotencyAlreadyInProgressError
from backend.common.pagination import paginate_list
from backend.common.pricing import PricingError, calculate_cart_pricing
from backend.common.runtime_state import FAULT_INJECTION_STATE
from backend.saga import c1_cancel_order, c2_release_hold, c3_refund_or_unlock
from backend.saga.logger import get_saga_trace_by_order
from backend.saga.orchestrator import resume_after_vietqr_confirm, start_checkout_saga

router = APIRouter(prefix="/api/v1", tags=["Orders, VietQR & Saga"])


class CheckoutItemInput(BaseModel):
    skuCode: str
    qty: int = Field(..., gt=0)
    warehouseId: Optional[str] = None


class CheckoutRequest(BaseModel):
    companyId: str
    userId: Optional[str] = None
    items: List[CheckoutItemInput]
    paymentMethod: str = "VIETQR"
    shippingAddress: str = ""
    voucherCodes: Optional[List[str]] = None
    bypassPrCheck: bool = False


class ConfirmTransferRequest(BaseModel):
    gatewayRef: Optional[str] = None


class CancelOrderRequest(BaseModel):
    reason: Optional[str] = "Khách hàng yêu cầu hủy đơn"


@router.post("/orders/checkout")
def checkout_order(
    req: CheckoutRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    """
    Start Checkout Saga Orchestration with Idempotency-Key support.
    If user is REQUESTER and order total exceeds `auto_approve_limit`, returns 409 REQUIRES_PR_APPROVAL
    so the UI can route to POST /api/v1/purchase-requests.
    """
    db = get_db()
    items_payload = [i.model_dump() for i in req.items]

    # Enforce internal PR approval threshold for REQUESTER role
    if req.userId and not req.bypassPrCheck:
        user = db.get_item(
            "B2B_Users",
            {"pk": f"COMP#{req.companyId}", "sk": f"USER#{req.userId}"},
        )
        if user and user.get("role") == "REQUESTER" and user.get("auto_approve_limit") is not None:
            try:
                preview = calculate_cart_pricing(
                    items=items_payload,
                    company_id=req.companyId,
                    voucher_codes=req.voucherCodes,
                    db=db,
                )
            except PricingError as exc:
                raise HTTPException(
                    status_code=400,
                    detail={"code": exc.code, "message": exc.message, **exc.details},
                ) from exc

            limit = int(user["auto_approve_limit"])
            if preview["grandTotal"] > limit:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "REQUIRES_PR_APPROVAL",
                        "message": (
                            f"Tổng đơn {preview['grandTotal']:,}đ vượt hạn mức tự duyệt {limit:,}đ "
                            f"của {user['full_name']}. Vui lòng gửi Yêu cầu mua hàng (PR) để APPROVER duyệt."
                        ),
                        "grandTotal": preview["grandTotal"],
                        "autoApproveLimit": limit,
                    },
                )

    try:
        result = start_checkout_saga(
            company_id=req.companyId,
            user_id=req.userId or "",
            items=items_payload,
            payment_method=req.paymentMethod,
            shipping_address=req.shippingAddress,
            voucher_codes=req.voucherCodes,
            idempotency_key=idempotency_key,
            db=db,
            fault_injection=FAULT_INJECTION_STATE,
        )
    except IdempotencyAlreadyInProgressError as exc:
        raise HTTPException(status_code=409, detail={"code": "IDEMPOTENCY_IN_PROGRESS", "message": str(exc)}) from exc

    return result


@router.get("/orders")
def list_orders(
    companyId: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=50, ge=1, le=100),
):
    """List orders from `B2B_Orders` with optional status/search filters and pagination."""
    db = get_db()
    orders = db.scan(
        "B2B_Orders",
        filter_fn=(lambda o: o.get("company_id") == companyId) if companyId else None,
    )
    status_upper = status.strip().upper() if status else None
    search_lower = search.strip().lower() if search else None

    clean = []
    for o in orders:
        o.pop("saga_state_snapshot", None)
        if status_upper and str(o.get("order_status", "")).upper() != status_upper:
            continue
        if search_lower:
            oid = str(o.get("order_id", "")).lower()
            title = str(o.get("title", "")).lower()
            if search_lower not in oid and search_lower not in title:
                continue
        clean.append(o)
    clean.sort(key=lambda x: int(x.get("created_at", 0)), reverse=True)
    paged = paginate_list(clean, page=page, page_size=pageSize)
    return {
        "orders": paged["items"],
        "items": paged["items"],
        "count": len(clean),
        "pagination": paged["pagination"],
    }


@router.get("/orders/{order_id}")
def get_order_detail(order_id: str):
    """Get full order details: meta, line items, payment transaction, shipments & saga trace."""
    db = get_db()
    order = db.get_item("B2B_Orders", {"pk": f"ORDER#{order_id}", "sk": "META"})
    if not order:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy đơn hàng {order_id}.")

    order.pop("saga_state_snapshot", None)
    items = db.query("B2B_Order_Items", pk=f"ORDER#{order_id}", sk_prefix="ITEM#")
    payment = db.get_item("Payment_Transactions", {"pk": f"ORDER#{order_id}", "sk": f"TXN#TXN-{order_id}"})
    shipments = db.query("B2B_Shipments_Invoices", pk=f"ORDER#{order_id}", sk_prefix="SHIP#")
    trace = get_saga_trace_by_order(order_id, db=db)

    return {
        "order": order,
        "items": items,
        "payment": payment,
        "shipments": shipments,
        "sagaTrace": trace,
    }


@router.get("/orders/{order_id}/vietqr")
def get_order_vietqr(order_id: str):
    """Retrieve dynamic VietQR payment info (accountNo, amount, memo, vietqrUrl) from DB."""
    db = get_db()
    txn = db.get_item(
        "Payment_Transactions",
        {"pk": f"ORDER#{order_id}", "sk": f"TXN#TXN-{order_id}"},
    )
    if not txn:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy giao dịch thanh toán cho đơn {order_id}.")
    if txn.get("payment_method") != "VIETQR":
        raise HTTPException(status_code=400, detail=f"Đơn {order_id} thanh toán bằng {txn.get('payment_method')}, không phải VietQR.")

    return {
        "orderId": order_id,
        "txnId": txn["txn_id"],
        "status": txn["status"],
        "bankId": txn.get("bank_id"),
        "bankName": txn.get("bank_name"),
        "accountNo": txn.get("account_no"),
        "accountName": txn.get("account_name"),
        "amount": txn["amount"],
        "memo": txn.get("memo"),
        "vietqrUrl": txn.get("vietqr_url"),
        "expiresAt": txn.get("expires_at"),
    }


@router.post("/orders/{order_id}/confirm-transfer")
def confirm_vietqr_transfer(order_id: str, req: ConfirmTransferRequest = ConfirmTransferRequest()):
    """Confirm bank transfer for a VIETQR order -> resumes Saga T4 -> T5."""
    db = get_db()
    try:
        return resume_after_vietqr_confirm(
            order_id=order_id,
            gateway_ref=req.gatewayRef,
            db=db,
            fault_injection=FAULT_INJECTION_STATE,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/sagas/{order_id}/trace")
def get_saga_trace(order_id: str):
    """Retrieve chronological Saga execution trace for Saga Inspector UI."""
    db = get_db()
    order = db.get_item("B2B_Orders", {"pk": f"ORDER#{order_id}", "sk": "META"})
    trace = get_saga_trace_by_order(order_id, db=db)
    if not trace and not order:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy log Saga cho đơn {order_id}.")

    return {
        "orderId": order_id,
        "sagaId": order.get("saga_id") if order else (trace[0]["saga_id"] if trace else None),
        "orderStatus": order.get("order_status") if order else "VALIDATION_FAILED",
        "steps": trace,
        "stepCount": len(trace),
    }


@router.post("/orders/{order_id}/cancel")
def cancel_order_by_buyer(
    order_id: str,
    req: CancelOrderRequest = CancelOrderRequest(),
    active_user: CurrentUser = Depends(get_current_user),
) -> Dict[str, Any]:
    """Allow buyer (or platform admin) to cancel an order before shipping via Saga C3 -> C2 -> C1."""
    db = get_db()
    order_key = {"pk": f"ORDER#{order_id}", "sk": "META"}
    order = db.get_item("B2B_Orders", order_key)
    if not order:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy đơn hàng {order_id}.")

    if active_user.role != Role.PLATFORM_ADMIN and order.get("company_id") != active_user.company_id:
        raise ForbiddenError("Bạn không có quyền hủy đơn hàng của doanh nghiệp khác.")

    current_status = str(order.get("order_status", ""))
    if current_status not in ("AWAITING_PAYMENT", "AWAITING_TRANSFER", "CONFIRMED", "PENDING"):
        raise AppError(
            error_code="ORDER_CANNOT_CANCEL",
            message=f"Đơn hàng đang ở trạng thái '{current_status}', không thể hủy.",
            status_code=409,
        )

    shipments = db.query("B2B_Shipments_Invoices", pk=f"ORDER#{order_id}", sk_prefix="SHIP#")
    for ship in shipments:
        if ship.get("status") in ("IN_TRANSIT", "DELIVERED"):
            raise AppError(
                error_code="ORDER_CANNOT_CANCEL",
                message="Đơn hàng đã bàn giao vận chuyển hoặc đã giao, không thể hủy.",
                status_code=409,
                details={"shipmentId": ship.get("shipment_id"), "shipmentStatus": ship.get("status")},
            )

    now = int(time.time())
    reason = (req.reason or "Khách hàng yêu cầu hủy đơn").strip()

    # Step C3: Refund wallet / unlock or refund Net-30 credit / cancel VietQR
    txn_key = {"pk": f"ORDER#{order_id}", "sk": f"TXN#TXN-{order_id}"}
    txn = db.get_item("Payment_Transactions", txn_key)
    if txn and txn.get("payment_method") == "NET30" and txn.get("status") == "CREDIT_COMMITTED":
        comp_key = {"pk": f"COMP#{txn['company_id']}", "sk": "PROFILE"}
        comp = db.get_item("B2B_Companies", comp_key)
        amt = int(txn.get("amount", 0))
        if comp and amt > 0:
            new_used = max(0, int(comp.get("used_credit", 0)) - amt)
            db.update_item(
                "B2B_Companies",
                comp_key,
                {"used_credit": new_used},
                expected_version=int(comp.get("version", 1)),
            )
        db.update_item("Payment_Transactions", txn_key, {"status": "REFUNDED", "refunded_at": now})
        c3_res = {"orderId": order_id, "action": "NET30_USED_CREDIT_REFUNDED", "amount": amt}
    else:
        c3_res = c3_refund_or_unlock.handler({"orderId": order_id}, db=db)

    # Step C2: Release HELD reservations AND restore COMMITTED stock if order was already CONFIRMED
    c2_res = c2_release_hold.handler({"orderId": order_id}, db=db)
    holds = db.query("Inventory_Reservations", pk=f"ORDER#{order_id}", sk_prefix="HOLD#")
    committed_holds = [h for h in holds if h.get("status") == "COMMITTED"]
    restored_committed = 0
    for h in committed_holds:
        qty = int(h["qty"])
        stock_key = {
            "pk": f"SKU#{h['shop_id']}#{h['sku_code']}",
            "sk": f"WAREHOUSE#{h['warehouse_id']}",
        }
        stock = db.get_item("Inventory_Stock", stock_key)
        if stock:
            db.update_item(
                "Inventory_Stock",
                stock_key,
                {"available_qty": int(stock.get("available_qty", 0)) + qty},
                expected_version=int(stock.get("version", 1)),
            )
        db.update_item(
            "Inventory_Reservations",
            {"pk": h["pk"], "sk": h["sk"]},
            {"status": "RELEASED", "released_at": now},
        )
        restored_committed += 1
    if restored_committed:
        c2_res["restoredCommittedCount"] = restored_committed

    # Step C1: Cancel order & shipments + notify shops
    c1_res = c1_cancel_order.handler({"orderId": order_id, "error": {"Cause": reason}}, db=db)
    db.update_item(
        "B2B_Orders",
        order_key,
        {"order_status": "CANCELLED_BY_BUYER", "cancel_reason": reason, "cancelled_at": now},
    )

    notified_shops: List[str] = []
    shop_ids = list(order.get("shop_ids") or [])
    for ship in shipments:
        db.update_item(
            "B2B_Shipments_Invoices",
            {"pk": ship["pk"], "sk": ship["sk"]},
            {"status": "CANCELLED", "cancelled_at": now},
        )
        if ship.get("shop_id") and ship["shop_id"] not in shop_ids:
            shop_ids.append(ship["shop_id"])

    for sid in shop_ids:
        notif_id = f"NTF-{uuid.uuid4().hex[:8].upper()}"
        db.put_item(
            "Shop_Notifications",
            {
                "pk": f"SHOP#{sid}",
                "sk": f"NOTIF#{now}#{notif_id}",
                "notification_id": notif_id,
                "shop_id": sid,
                "order_id": order_id,
                "title": f"Đơn hàng {order_id} đã bị khách hủy",
                "message": f"Khách hàng {order.get('company_id')} đã hủy đơn {order_id}. Lý do: {reason}",
                "is_read": False,
                "created_at": now,
            },
        )
        notified_shops.append(sid)

    return {
        "ok": True,
        "orderId": order_id,
        "orderStatus": "CANCELLED_BY_BUYER",
        "reason": reason,
        "compensation": {"c3": c3_res, "c2": c2_res, "c1": c1_res},
        "notifiedShops": notified_shops,
    }


@router.get("/orders/{order_id}/invoices")
def get_order_vat_invoices(order_id: str) -> Dict[str, Any]:
    """Assemble full VAT invoice documents per shop for an order (used for View & Print/PDF)."""
    db = get_db()
    order = db.get_item("B2B_Orders", {"pk": f"ORDER#{order_id}", "sk": "META"})
    if not order:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy đơn hàng {order_id}.")

    company_id = str(order.get("company_id") or "")
    buyer_comp = db.get_item("B2B_Companies", {"pk": f"COMP#{company_id}", "sk": "PROFILE"}) or {}
    vat_profile = db.get_item("Company_Addresses", {"pk": f"COMP#{company_id}", "sk": "INVOICE_INFO"}) or {}
    payment = db.get_item("Payment_Transactions", {"pk": f"ORDER#{order_id}", "sk": f"TXN#TXN-{order_id}"}) or {}
    all_items = db.query("B2B_Order_Items", pk=f"ORDER#{order_id}", sk_prefix="ITEM#")
    shipments = db.query("B2B_Shipments_Invoices", pk=f"ORDER#{order_id}", sk_prefix="SHIP#")

    buyer_info = {
        "companyId": company_id,
        "companyName": vat_profile.get("company_name") or buyer_comp.get("company_name") or buyer_comp.get("name") or company_id,
        "taxCode": vat_profile.get("tax_code") or buyer_comp.get("tax_code") or "",
        "taxAddress": vat_profile.get("tax_address") or buyer_comp.get("address") or "",
        "invoiceEmail": vat_profile.get("invoice_email") or "",
    }

    invoices: List[Dict[str, Any]] = []
    for ship in shipments:
        sid = ship.get("shop_id", "")
        shop_rec = db.get_item("Shops", {"pk": f"SHOP#{sid}", "sk": "PROFILE"}) or {}
        shop_items = [it for it in all_items if it.get("shop_id") == sid]
        invoices.append(
            {
                "invoiceNumber": ship.get("invoice_number"),
                "issued": ship.get("invoice_number") is not None,
                "orderId": order_id,
                "shipmentId": ship.get("shipment_id"),
                "shipmentStatus": ship.get("status"),
                "deliveredAt": ship.get("delivered_at"),
                "paymentMethod": order.get("payment_method") or payment.get("payment_method"),
                "paymentStatus": payment.get("status"),
                "seller": {
                    "shopId": sid,
                    "shopName": shop_rec.get("shop_name") or shop_rec.get("name") or sid,
                    "taxCode": shop_rec.get("tax_code") or "",
                    "address": shop_rec.get("address") or "TP.HCM",
                },
                "buyer": buyer_info,
                "items": shop_items,
                "subtotal": int(ship.get("subtotal", 0)),
                "vatAmount": int(ship.get("vat_amount", 0)),
                "totalAmount": int(ship.get("total_amount", 0)),
            }
        )

    return {
        "orderId": order_id,
        "orderStatus": order.get("order_status"),
        "buyer": buyer_info,
        "invoices": invoices,
    }
