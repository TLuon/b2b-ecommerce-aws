"""Person B REST API routers and A<->B contract wiring."""

from __future__ import annotations

from backend.api.admin import router as admin_router
from backend.api.ai_copilot import router as ai_copilot_router
from backend.api.analytics import router as analytics_router
from backend.api.auth import router as auth_router
from backend.api.chat import router as chat_router
from backend.api.event_handlers import handle_order_confirmed, wire_phase_b4_event_handlers
from backend.api.flash_sales import router as flash_sales_router
from backend.api.profile_notifications import router as profile_notifications_router
from backend.api.reviews_tickets import router as reviews_tickets_router
from backend.api.tenders import router as tenders_router
from backend.api.vouchers import apply_vouchers, router as vouchers_router
from backend.api.wallet import (
    credit_loyalty_points,
    debit_wallet,
    refund_wallet,
    router as wallet_router,
)
from backend.common.contracts import (
    TenderAwardOrderRequest,
    TenderAwardOrderResult,
    register_tender_order_handler,
    register_voucher_handler,
    register_wallet_handlers,
)


def _create_order_from_tender_via_person_a(
    req: TenderAwardOrderRequest,
) -> TenderAwardOrderResult:
    """Contract C4 handler: create a confirmed B2B order from an awarded tender."""
    import time
    import uuid
    from backend.common.db import get_db

    store = get_db()
    now = int(time.time())
    order_id = f"O-TND-{now}-{uuid.uuid4().hex[:4].upper()}"
    order_item = {
        "pk": f"ORDER#{order_id}",
        "sk": "META",
        "order_id": order_id,
        "company_id": req.company_id,
        "user_id": "TENDER-AWARD",
        "shop_ids": [req.shop_id],
        "title": req.title,
        "grand_total": req.total_bid_amount,
        "total_amount": req.total_bid_amount,
        "payment_method": "NET30",
        "order_status": "CONFIRMED_FROM_TENDER",
        "source": "TENDER_AWARD",
        "tender_id": req.tender_id,
        "target_qty": req.target_qty,
        "bid_unit_price": req.bid_unit_price,
        "warranty_months": req.warranty_months,
        "delivery_days": req.delivery_days,
        "created_at": now,
        "updated_at": now,
    }
    store.put_item("B2B_Orders", order_item)
    return TenderAwardOrderResult(
        order_id=order_id,
        tender_id=req.tender_id,
        shop_id=req.shop_id,
        total_amount=req.total_bid_amount,
        order_status="CONFIRMED_FROM_TENDER",
    )


def wire_phase_b1_contracts() -> None:
    """Bind concrete Phase B1 services into shared A<->B contracts (C1, C2 & C4)."""
    register_voucher_handler(apply_vouchers)
    register_wallet_handlers(
        debit_fn=debit_wallet,
        refund_fn=refund_wallet,
        loyalty_fn=credit_loyalty_points,
    )
    register_tender_order_handler(_create_order_from_tender_via_person_a)


__all__ = [
    "vouchers_router",
    "wallet_router",
    "flash_sales_router",
    "tenders_router",
    "chat_router",
    "reviews_tickets_router",
    "ai_copilot_router",
    "analytics_router",
    "admin_router",
    "auth_router",
    "profile_notifications_router",
    "handle_order_confirmed",
    "wire_phase_b1_contracts",
    "wire_phase_b4_event_handlers",
]
