"""Person B REST API routers and A<->B contract wiring."""

from __future__ import annotations

from backend.api.admin import router as admin_router
from backend.api.ai_copilot import router as ai_copilot_router
from backend.api.analytics import router as analytics_router
from backend.api.chat import router as chat_router
from backend.api.event_handlers import handle_order_confirmed, wire_phase_b4_event_handlers
from backend.api.flash_sales import router as flash_sales_router
from backend.api.reviews_tickets import router as reviews_tickets_router
from backend.api.tenders import router as tenders_router
from backend.api.vouchers import apply_vouchers, router as vouchers_router
from backend.api.wallet import (
    credit_loyalty_points,
    debit_wallet,
    refund_wallet,
    router as wallet_router,
)
from backend.common.contracts import register_voucher_handler, register_wallet_handlers


def wire_phase_b1_contracts() -> None:
    """Bind concrete Phase B1 services into shared A<->B contracts (C1 & C2)."""
    register_voucher_handler(apply_vouchers)
    register_wallet_handlers(
        debit_fn=debit_wallet,
        refund_fn=refund_wallet,
        loyalty_fn=credit_loyalty_points,
    )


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
    "handle_order_confirmed",
    "wire_phase_b1_contracts",
    "wire_phase_b4_event_handlers",
]
