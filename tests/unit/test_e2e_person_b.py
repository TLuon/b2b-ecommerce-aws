"""End-to-End Integration Test Suite for Person B (B0..B4, TC-12..TC-18) via local_runner."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pytest
from fastapi.testclient import TestClient

from backend.common.contracts import (
    OrderConfirmedEvent,
    clear_local_event_handlers,
    publish_event,
)
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all
from backend.local_runner import create_app


@pytest.fixture()
def e2e_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    clear_local_event_handlers()
    seed_all(reset=True, db=db, cache=cache)

    app = create_app()
    with TestClient(app) as client:
        yield client, db, cache

    clear_local_event_handlers()
    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_full_person_b_e2e_journey_tc12_to_tc18(e2e_client):
    client, db, _ = e2e_client

    # 1. Health & Meta check
    h = client.get("/health").json()
    assert h["status"] == "ok"
    assert h["faultInject"] == "NONE"

    # 2. TC-16: AI Procurement Copilot (20M budget / 15 staff) + TC-12: Multi-tier Vouchers
    r_cop = client.post(
        "/api/v1/ai/procurement-copilot",
        json={"prompt": "Ngân sách 20 triệu mua đồ setup cho 15 nhân viên mới"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_cop.status_code == 200
    cop = r_cop.json()
    assert cop["estimatedTotal"] <= 20_000_000
    assert len(cop["recommendedItems"]) >= 3

    r_prev = client.post(
        "/api/v1/vouchers/preview",
        json={
            "company_id": "COMP-001",
            "items": [
                {
                    "shop_id": "SHOP-ANPHAT",
                    "sku_code": "A4-DD70",
                    "qty": 10,
                    "unit_price": 313_500,
                    "line_subtotal": 3_135_000,
                },
                {
                    "shop_id": "SHOP-MINHLONG",
                    "sku_code": "TONER-HP78A",
                    "qty": 2,
                    "unit_price": 1_250_000,
                    "line_subtotal": 2_500_000,
                },
            ],
            "platform_voucher_code": "OFFICEHUB10",
            "shop_voucher_codes": {"SHOP-ANPHAT": "ANPHAT50K"},
        },
    )
    assert r_prev.status_code == 200
    assert r_prev.json()["total_discount"] == 550_000

    # 3. TC-17: Flash Sale claim (< 2ms RAM lock) + TC-13: B2B Reverse Auction Award -> Order
    r_fs = client.post(
        "/api/v1/flash-sales/FLASH-GOLD-01/claim",
        json={"skuCode": "INK-CAN325", "qty": 2},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_fs.status_code == 200
    assert r_fs.json()["remainingQty"] == 8

    r_award = client.post(
        "/api/v1/tenders/TND-2026-001/award",
        json={"shopId": "SHOP-HOANGGIA"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_award.status_code == 200
    award_order_id = r_award.json()["orderId"]
    assert db.get_item("B2B_Orders", f"ORDER#{award_order_id}", "META") is not None

    # 4. Contract C3: EventBridge order.confirmed -> Loyalty + CDP 90d TTL + Data Lake parquet_orders
    evt = OrderConfirmedEvent(
        order_id="O-20261213-E2E",
        company_id="COMP-002",
        shop_ids=["SHOP-ANPHAT"],
        total_amount=60_000_000,
        payment_method="VIETQR",
    )
    pub = publish_event("officehub.order.confirmed", evt.model_dump())
    assert pub["handlersInvoked"] >= 1

    bal2 = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-bm-req"}).json()
    assert bal2["membershipTier"] == "GOLD"  # Upgraded from SILVER (450 + 600 = 1,050 pts)

    # 5. TC-15: Two-way In-App Chat Buyer <-> Shop
    r_chat_b = client.post(
        "/api/v1/chat/messages",
        json={"shopId": "SHOP-ANPHAT", "messageText": "Kiểm tra giúp mình đơn E2E nhé", "skuRef": "A4-DD70"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_chat_b.status_code == 201
    r_chat_s = client.post(
        "/api/v1/chat/messages",
        json={"companyId": "COMP-001", "messageText": "Dạ bên em đang đóng gói ngay ạ!"},
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_chat_s.status_code == 201
    r_hist = client.get(
        "/api/v1/chat/conversations/COMP-001__SHOP-ANPHAT/messages",
        params={"mark_read": "true"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert len(r_hist.json()["messages"]) == 4

    # 6. TC-14: Post-sale Review + Dispute Ticket -> Admin Refund 500k to Wallet + Settlement Payout
    r_rev = client.post(
        "/api/v1/orders/O-20261129-0001/reviews",
        json={"skuCode": "A4-DD70", "rating": 5, "comment": "Rất hài lòng chất lượng giấy"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_rev.status_code == 201

    r_res = client.patch(
        "/api/v1/admin/support-tickets/TCK-2026-0001/resolve",
        json={
            "decision": "APPROVE_REFUND",
            "approvedRefundAmount": 500_000,
            "adminNote": "E2E duyệt bồi thường 500k",
        },
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_res.status_code == 200
    assert r_res.json()["walletRefund"]["new_balance"] == 5_500_000
    assert r_res.json()["settlementAdjustment"]["newNetPayout"] == 7_678_000

    r_payout = client.post(
        "/api/v1/admin/settlements/SETTLE-HG-O-20261129-0001/payout",
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_payout.status_code == 200
    assert r_payout.json()["settlement"]["status"] == "PAID_OUT"

    # 7. TC-18: Athena SQL sees newly confirmed EventBridge order in parquet_orders
    r_ath = client.post(
        "/api/v1/admin/analytics/athena-query",
        json={"query": "SELECT SUM(total_amount) AS rev FROM parquet_orders WHERE order_id LIKE 'O-20261213-E2E%';"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_ath.status_code == 200
    assert r_ath.json()["results"][0]["rev"] == 60_000_000

    # 8. Admin KYB live unlock + Chaos Panel toggle
    r_kyb = client.patch(
        "/api/v1/admin/companies/COMP-003/credit",
        json={"kybStatus": "VERIFIED", "creditLimit": 50_000_000, "paymentTerms": "NET_30"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_kyb.status_code == 200
    r_tnd_comp3 = client.post(
        "/api/v1/tenders",
        json={
            "title": "Gói thầu sau khi mở khóa KYB COMP-003",
            "category": "SAFETY",
            "targetQty": 50,
            "maxBudget": 10_000_000,
            "deliveryDeadline": "2027-04-01",
        },
        headers={"X-Demo-User": "u-tp-admin"},
    )
    assert r_tnd_comp3.status_code == 201

    r_chaos = client.post(
        "/api/v1/admin/demo/fault-injection",
        json={"mode": "PAYMENT_FAIL"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_chaos.status_code == 200
    assert client.get("/health").json()["faultInject"] == "PAYMENT_FAIL"
