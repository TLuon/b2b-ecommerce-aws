"""Unit tests for Phase B2.3 — Product Reviews & Maker-Checker Dispute Tickets (FR-65..67, TC-14)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from backend.api.reviews_tickets import router as reviews_tickets_router
from backend.api.wallet import (
    credit_loyalty_points,
    debit_wallet,
    refund_wallet,
    router as wallet_router,
)
from backend.common.contracts import register_wallet_handlers
from backend.common.errors import AppError
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all


@pytest.fixture()
def post_sale_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    seed_all(reset=True, db=db, cache=cache)
    # Wire real Phase B1 Wallet handlers so TC-14 tests true cross-module integration
    register_wallet_handlers(
        debit_fn=debit_wallet,
        refund_fn=refund_wallet,
        loyalty_fn=credit_loyalty_points,
    )

    app = FastAPI()

    @app.exception_handler(AppError)
    async def _err(_req: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    app.include_router(reviews_tickets_router)
    app.include_router(wallet_router)
    with TestClient(app) as client:
        yield client, db

    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_product_reviews_submit_average_and_ownership_guard(post_sale_client):
    client, _ = post_sale_client

    # Seeded review for A4-DD70 has 1 review (5 stars)
    r_init = client.get("/api/v1/products/A4-DD70/reviews")
    assert r_init.status_code == 200
    assert r_init.json()["reviewCount"] == 1
    assert r_init.json()["averageRating"] == 5.0

    # COMP-002 tries reviewing COMP-001's order -> 403 FORBIDDEN
    r_other = client.post(
        "/api/v1/orders/O-20261129-0001/reviews",
        json={"skuCode": "CHAIR-ERGO", "rating": 4, "comment": "Review trái phép"},
        headers={"X-Demo-User": "u-bm-req"},
    )
    assert r_other.status_code == 403

    # COMP-001 reviews CHAIR-ERGO (seeded already has 1 review of 5 stars from COMP-002 -> avg becomes 4.5)
    r_ok = client.post(
        "/api/v1/orders/O-20261129-0001/reviews",
        json={"skuCode": "CHAIR-ERGO", "rating": 4, "comment": "Ghế chắc chắn, giao đúng hẹn."},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_ok.status_code == 201

    r_avg = client.get("/api/v1/products/CHAIR-ERGO/reviews")
    assert r_avg.status_code == 200
    assert r_avg.json()["reviewCount"] == 2
    assert r_avg.json()["averageRating"] == 4.5


def test_support_ticket_creation_and_role_scoped_listing(post_sale_client):
    client, _ = post_sale_client

    # Create a new ticket against SHOP-ANPHAT on order O-20261129-0001
    r_new = client.post(
        "/api/v1/orders/O-20261129-0001/support-tickets",
        json={
            "shopId": "SHOP-ANPHAT",
            "type": "DAMAGED_GOODS",
            "description": "1 thùng giấy A4 bị rách góc khi giao hàng",
            "requestedRefundAmount": 300_000,
        },
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_new.status_code == 201
    assert r_new.json()["status"] == "OPEN"

    # Buyer COMP-001 sees both tickets (seeded TCK-2026-0001 + new ticket)
    r_buyer = client.get("/api/v1/support-tickets", headers={"X-Demo-User": "u-sv-req"})
    assert r_buyer.json()["count"] == 2

    # COMP-002 sees 0 tickets
    r_comp2 = client.get("/api/v1/support-tickets", headers={"X-Demo-User": "u-bm-req"})
    assert r_comp2.json()["count"] == 0

    # Shop Hoang Gia only sees TCK-2026-0001
    r_hg = client.get("/api/v1/support-tickets", headers={"X-Demo-User": "u-hg-owner"})
    assert r_hg.json()["count"] == 1
    assert r_hg.json()["tickets"][0]["ticket_id"] == "TCK-2026-0001"

    # Platform Admin sees all tickets
    r_admin = client.get("/api/v1/support-tickets", headers={"X-Demo-User": "u-platform"})
    assert r_admin.json()["count"] == 2


def test_tc14_maker_checker_dispute_resolution_refunds_wallet_and_deducts_settlement(post_sale_client):
    client, db = post_sale_client

    # Wrong shop tries responding to Hoang Gia's ticket -> 403
    r_wrong = client.patch(
        "/api/v1/shops/SHOP-ANPHAT/support-tickets/TCK-2026-0001/respond",
        json={"shopResponse": "Trả lời nhầm shop", "agreeToRefund": True},
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_wrong.status_code == 403

    # Shop Hoang Gia submits explanation -> SHOP_RESPONDED
    r_resp = client.patch(
        "/api/v1/shops/SHOP-HOANGGIA/support-tickets/TCK-2026-0001/respond",
        json={"shopResponse": "Xác nhận lỗi đóng gói, đồng ý bồi thường 500k.", "agreeToRefund": True},
        headers={"X-Demo-User": "u-hg-owner"},
    )
    assert r_resp.status_code == 200
    assert r_resp.json()["ticket"]["status"] == "SHOP_RESPONDED"

    # Non-admin tries resolving -> 403
    r_non_admin = client.patch(
        "/api/v1/admin/support-tickets/TCK-2026-0001/resolve",
        json={"decision": "APPROVE_REFUND", "approvedRefundAmount": 500_000, "adminNote": "Tự duyệt"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_non_admin.status_code == 403

    # TC-14: Platform Admin resolves & approves 500,000 VND compensation
    r_res = client.patch(
        "/api/v1/admin/support-tickets/TCK-2026-0001/resolve",
        json={
            "decision": "APPROVE_REFUND",
            "approvedRefundAmount": 500_000,
            "adminNote": "Shop xác nhận lỗi đóng gói, duyệt hoàn 500.000đ vào ví khách.",
        },
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_res.status_code == 200
    body = r_res.json()
    assert body["ticket"]["status"] == "RESOLVED"
    assert body["walletRefund"]["new_balance"] == 5_500_000
    assert body["settlementAdjustment"]["newNetPayout"] == 7_678_000  # 8,178,000 - 500,000

    # Verify Buyer's live Wallet API immediately shows 5,500,000 VND + REFUND ledger entry
    bal = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-req"}).json()
    assert bal["balance"] == 5_500_000
    assert bal["transactions"][0]["txn_type"] == "REFUND"
    assert bal["transactions"][0]["amount"] == 500_000

    # Verify Shop_Settlements in DB deducted 500,000 VND
    settle = db.get_item("Shop_Settlements", "SHOP#SHOP-HOANGGIA", "SETTLE#O-20261129-0001")
    assert settle["dispute_deduction"] == 500_000
    assert settle["net_payout"] == 7_678_000

    # Re-resolving already closed ticket -> 409 OPTIMISTIC_LOCK_CONFLICT (no double refund)
    r_again = client.patch(
        "/api/v1/admin/support-tickets/TCK-2026-0001/resolve",
        json={"decision": "APPROVE_REFUND", "approvedRefundAmount": 500_000, "adminNote": "Duyệt lại"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_again.status_code == 409
    assert r_again.json()["errorCode"] == "OPTIMISTIC_LOCK_CONFLICT"


def test_review_delivered_guard_refund_cap_and_reject_branch(post_sale_client):
    client, db = post_sale_client

    # Non-delivered order cannot be reviewed -> 422
    db.put_item(
        "B2B_Orders",
        {
            "pk": "ORDER#O-PENDING-1",
            "sk": "META",
            "order_id": "O-PENDING-1",
            "company_id": "COMP-001",
            "shop_ids": ["SHOP-ANPHAT"],
            "total_amount": 1_000_000,
            "order_status": "PENDING_SAGA",
        },
    )
    r_not_deliv = client.post(
        "/api/v1/orders/O-PENDING-1/reviews",
        json={"skuCode": "A4-DD70", "rating": 5, "comment": "Chưa giao đã đánh giá"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_not_deliv.status_code == 422

    # Whitespace-only ticket description -> 422
    r_blank = client.post(
        "/api/v1/orders/O-20261129-0001/support-tickets",
        json={"shopId": "SHOP-ANPHAT", "description": "     ", "requestedRefundAmount": 100_000},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_blank.status_code == 422

    # Approved refund exceeding order total (31,486,400) -> 422 VALIDATION_ERROR
    r_over = client.patch(
        "/api/v1/admin/support-tickets/TCK-2026-0001/resolve",
        json={"decision": "APPROVE_REFUND", "approvedRefundAmount": 99_000_000, "adminNote": "Gõ nhầm"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_over.status_code == 422
    assert r_over.json()["errorCode"] == "VALIDATION_ERROR"

    # Admin REJECT decision closes ticket without touching wallet or settlement
    r_rej = client.patch(
        "/api/v1/admin/support-tickets/TCK-2026-0001/resolve",
        json={"decision": "REJECT", "approvedRefundAmount": 0, "adminNote": "Không đủ bằng chứng ảnh"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_rej.status_code == 200
    assert r_rej.json()["ticket"]["status"] == "REJECTED"
    assert r_rej.json()["walletRefund"] is None
    assert client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-req"}).json()["balance"] == 5_000_000
