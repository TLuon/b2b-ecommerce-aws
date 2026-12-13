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

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field

from backend.common.db import get_db
from backend.common.idempotency import IdempotencyAlreadyInProgressError
from backend.common.pricing import PricingError, calculate_cart_pricing
from backend.common.runtime_state import FAULT_INJECTION_STATE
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
def list_orders(companyId: Optional[str] = Query(default=None)):
    """List orders from `B2B_Orders`."""
    db = get_db()
    orders = db.scan(
        "B2B_Orders",
        filter_fn=(lambda o: o.get("company_id") == companyId) if companyId else None,
    )
    # Strip internal saga_state_snapshot from response
    clean = []
    for o in orders:
        o.pop("saga_state_snapshot", None)
        clean.append(o)
    clean.sort(key=lambda x: int(x.get("created_at", 0)), reverse=True)
    return {"orders": clean, "count": len(clean)}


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
