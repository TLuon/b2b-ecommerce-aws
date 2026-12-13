"""Integration contracts (C1..C4) shared between Person A and Person B.

Person A and Person B develop independently against these Pydantic DTOs and contract
functions. In Phase 0, default stubs allow independent local testing; in Phases 1-4,
concrete service implementations register themselves without breaking callers.
"""

from __future__ import annotations

import json
import time
import uuid
from typing import Any, Callable

import boto3
from pydantic import BaseModel, Field

from backend.common.config import FaultInjectMode, get_settings
from backend.common.errors import ValidationError

# ==============================================================================
# C1 — Voucher Pricing Contract (Person A calls Person B in /carts/price & Saga T0)
# ==============================================================================


class CartLineItemDTO(BaseModel):
    shop_id: str
    sku_code: str
    qty: int = Field(gt=0)
    unit_price: int = Field(ge=0)
    line_subtotal: int = Field(ge=0)


class VoucherApplyRequest(BaseModel):
    company_id: str
    items: list[CartLineItemDTO]
    platform_voucher_code: str | None = None
    shop_voucher_codes: dict[str, str] = Field(default_factory=dict)


class VoucherDiscountItem(BaseModel):
    scope: str  # "PLATFORM" | "SHOP"
    code: str
    shop_id: str | None = None
    discount_amount: int = Field(ge=0)


class VoucherApplyResult(BaseModel):
    subtotal_before_vouchers: int
    shop_discount_total: int = 0
    platform_discount_total: int = 0
    total_discount: int = 0
    final_payable_amount: int
    applied_vouchers: list[VoucherDiscountItem] = Field(default_factory=list)


VoucherHandlerFn = Callable[[VoucherApplyRequest], VoucherApplyResult]
_voucher_handler: VoucherHandlerFn | None = None


def register_voucher_handler(fn: VoucherHandlerFn) -> None:
    """Register concrete apply_vouchers implementation (done by Person B in Phase 1)."""
    global _voucher_handler
    _voucher_handler = fn


def apply_vouchers_contract(request: VoucherApplyRequest) -> VoucherApplyResult:
    """Invoke registered voucher calculator or Phase 0 zero-discount stub."""
    if _voucher_handler is not None:
        return _voucher_handler(request)
    subtotal = sum(item.line_subtotal for item in request.items)
    return VoucherApplyResult(
        subtotal_before_vouchers=subtotal,
        shop_discount_total=0,
        platform_discount_total=0,
        total_discount=0,
        final_payable_amount=subtotal,
        applied_vouchers=[],
    )


# ==============================================================================
# C2 — Wallet Saga Contract (Person A calls Person B in Saga T3 & C3)
# ==============================================================================


class WalletDebitRequest(BaseModel):
    company_id: str
    order_id: str
    amount: int = Field(gt=0)
    idempotency_key: str
    note: str = "Thanh toán đơn hàng bằng Ví OfficeHub"


class WalletRefundRequest(BaseModel):
    company_id: str
    order_id: str
    amount: int = Field(gt=0)
    idempotency_key: str
    reason: str = "Hoàn tiền tức thì vào Ví OfficeHub"


class WalletOperationResult(BaseModel):
    txn_id: str
    company_id: str
    order_id: str
    amount: int
    new_balance: int
    status: str = "SUCCEEDED"


WalletDebitFn = Callable[[WalletDebitRequest], WalletOperationResult]
WalletRefundFn = Callable[[WalletRefundRequest], WalletOperationResult]
LoyaltyCreditFn = Callable[[str, str, int], dict[str, Any]]

_wallet_debit_handler: WalletDebitFn | None = None
_wallet_refund_handler: WalletRefundFn | None = None
_loyalty_credit_handler: LoyaltyCreditFn | None = None


def register_wallet_handlers(
    *,
    debit_fn: WalletDebitFn,
    refund_fn: WalletRefundFn,
    loyalty_fn: LoyaltyCreditFn | None = None,
) -> None:
    """Register concrete Wallet service implementations (done by Person B in Phase 1)."""
    global _wallet_debit_handler, _wallet_refund_handler, _loyalty_credit_handler
    _wallet_debit_handler = debit_fn
    _wallet_refund_handler = refund_fn
    _loyalty_credit_handler = loyalty_fn


def debit_wallet_contract(request: WalletDebitRequest) -> WalletOperationResult:
    if _wallet_debit_handler is not None:
        return _wallet_debit_handler(request)
    return WalletOperationResult(
        txn_id=f"WTXN-STUB-{uuid.uuid4().hex[:8]}",
        company_id=request.company_id,
        order_id=request.order_id,
        amount=request.amount,
        new_balance=0,
        status="STUB_SUCCEEDED",
    )


def refund_wallet_contract(request: WalletRefundRequest) -> WalletOperationResult:
    if _wallet_refund_handler is not None:
        return _wallet_refund_handler(request)
    return WalletOperationResult(
        txn_id=f"WTXN-STUB-{uuid.uuid4().hex[:8]}",
        company_id=request.company_id,
        order_id=request.order_id,
        amount=request.amount,
        new_balance=request.amount,
        status="STUB_SUCCEEDED",
    )


def credit_loyalty_points_contract(company_id: str, order_id: str, total_amount: int) -> dict[str, Any]:
    if _loyalty_credit_handler is not None:
        return _loyalty_credit_handler(company_id, order_id, total_amount)
    points_earned = total_amount // 100_000
    return {
        "companyId": company_id,
        "orderId": order_id,
        "pointsEarned": points_earned,
        "status": "STUB_SUCCEEDED",
    }


# ==============================================================================
# C3 — EventBridge Event Contract (Person A emits T5 -> Person B listens)
# ==============================================================================


class OrderConfirmedEvent(BaseModel):
    order_id: str
    company_id: str
    shop_ids: list[str]
    total_amount: int
    payment_method: str = "VIETQR"
    confirmed_at: int = Field(default_factory=lambda: int(time.time()))


LocalEventHandlerFn = Callable[[str, dict[str, Any]], Any]
_local_event_handlers: dict[str, list[LocalEventHandlerFn]] = {}


def register_local_event_handler(detail_type: str, handler: LocalEventHandlerFn) -> None:
    """Subscribe a local handler to an EventBridge detail_type idempotently."""
    handlers = _local_event_handlers.setdefault(detail_type, [])
    if handler not in handlers:
        handlers.append(handler)


def clear_local_event_handlers() -> None:
    """Clear local event handlers (useful for isolated unit tests)."""
    _local_event_handlers.clear()


def publish_event(detail_type: str, payload: dict[str, Any], source: str = "officehub.marketplace") -> dict[str, Any]:
    """Publish domain event to EventBridge (AWS) or local subscribers (Local)."""
    settings = get_settings()
    if settings.app_env == "aws":
        client = boto3.client("events", region_name=settings.aws_region)
        resp = client.put_events(
            Entries=[
                {
                    "Source": source,
                    "DetailType": detail_type,
                    "Detail": json.dumps(payload, ensure_ascii=False),
                    "EventBusName": settings.event_bus_name,
                }
            ]
        )
        return {"mode": "aws", "detailType": detail_type, "failedEntryCount": resp.get("FailedEntryCount", 0)}

    dispatched = []
    for handler in _local_event_handlers.get(detail_type, []):
        dispatched.append(handler(detail_type, payload))
    return {
        "mode": "local",
        "detailType": detail_type,
        "handlersInvoked": len(dispatched),
        "results": dispatched,
    }


# ==============================================================================
# C4 — Tender-to-Order Checkout & Shared Chaos Engineering Fault Flag
# ==============================================================================


class TenderAwardOrderRequest(BaseModel):
    tender_id: str
    company_id: str
    shop_id: str
    title: str
    target_qty: int = Field(gt=0)
    bid_unit_price: int = Field(gt=0)
    total_bid_amount: int = Field(gt=0)
    warranty_months: int = 12
    delivery_days: int = 14


class TenderAwardOrderResult(BaseModel):
    order_id: str
    tender_id: str
    shop_id: str
    total_amount: int
    order_status: str = "CONFIRMED_FROM_TENDER"


TenderOrderHandlerFn = Callable[[TenderAwardOrderRequest], TenderAwardOrderResult]
_tender_order_handler: TenderOrderHandlerFn | None = None


def register_tender_order_handler(fn: TenderOrderHandlerFn) -> None:
    """Register Person A's checkout integration when available."""
    global _tender_order_handler
    _tender_order_handler = fn


def create_order_from_tender_contract(request: TenderAwardOrderRequest) -> TenderAwardOrderResult:
    """Create official B2B order on tender award (Person A checkout or local DB stub)."""
    if _tender_order_handler is not None:
        return _tender_order_handler(request)

    from backend.database.client import get_db

    order_id = f"O-TND-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    db = get_db()
    now = int(time.time())
    db.put_item(
        "B2B_Orders",
        {
            "pk": f"ORDER#{order_id}",
            "sk": "META",
            "order_id": order_id,
            "tender_id": request.tender_id,
            "company_id": request.company_id,
            "shop_ids": [request.shop_id],
            "title": request.title,
            "target_qty": request.target_qty,
            "unit_price": request.bid_unit_price,
            "total_amount": request.total_bid_amount,
            "warranty_months": request.warranty_months,
            "delivery_days": request.delivery_days,
            "order_status": "CONFIRMED_FROM_TENDER",
            "created_at": now,
        },
    )
    return TenderAwardOrderResult(
        order_id=order_id,
        tender_id=request.tender_id,
        shop_id=request.shop_id,
        total_amount=request.total_bid_amount,
        order_status="CONFIRMED_FROM_TENDER",
    )


VALID_FAULT_MODES: set[str] = {"NONE", "HOLD_FAIL", "PAYMENT_FAIL", "SHIPPING_FAIL"}


def get_fault_injection() -> FaultInjectMode:
    """Read shared Chaos Engineering FAULT_INJECT flag (DB overrides env default)."""
    from backend.database.client import get_db

    db = get_db()
    record = db.get_item("System_Config", "CONFIG#CHAOS", "FAULT_INJECT")
    if record and record.get("mode") in VALID_FAULT_MODES:
        return record["mode"]
    return get_settings().fault_inject


def set_fault_injection(mode: FaultInjectMode, updated_by: str = "u-platform") -> dict[str, Any]:
    """Persist shared Chaos Engineering FAULT_INJECT flag for Saga T2/T3/T4."""
    if mode not in VALID_FAULT_MODES:
        raise ValidationError(
            f"Unsupported fault injection mode: {mode}",
            details={"allowedModes": sorted(VALID_FAULT_MODES)},
        )

    from backend.database.client import get_db

    db = get_db()
    now = int(time.time())
    item = {
        "pk": "CONFIG#CHAOS",
        "sk": "FAULT_INJECT",
        "mode": mode,
        "updated_by": updated_by,
        "updated_at": now,
    }
    db.put_item("System_Config", item)
    return item
