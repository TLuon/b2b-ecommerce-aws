"""End-to-End Integration Test Suite for Cycle B1.2 (B0 -> B6):
- Real JWT Auth login (Admin, 3 Shops, Buyer) & new Buyer/Shop registration
- Admin KYB approval + Buyer Notification Bell
- Wallet Top-up via VietQR (Vietcombank 9344566957 - TRAN THANH LUON)
- Net-30 Checkout -> Repay Credit
- Wallet Checkout -> Buyer Cancel Order (Saga C3 -> C2 -> C1)
- VietQR Checkout -> Confirm Transfer -> Shop Deliver -> VAT Invoice -> Admin Payout -> Dashboards
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pytest
from fastapi.testclient import TestClient

from backend.common.contracts import clear_local_event_handlers
from backend.common.runtime_state import reset_fault_injection
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all
from backend.local_runner import create_app


@pytest.fixture()
def v2_e2e_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    clear_local_event_handlers()
    reset_fault_injection()
    seed_all(reset=True)

    app = create_app()
    with TestClient(app) as client:
        yield client, db

    clear_local_event_handlers()
    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_cycle_b12_full_e2e_auth_finance_invoices_and_dashboards(v2_e2e_client) -> None:
    client, _db = v2_e2e_client

    # 1. Admin & Shop An Phat login via real JWT
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@officehub.vn", "password": "123456"},
    ).json()["accessToken"]
    shop_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "anphat@officehub.vn", "password": "123456"},
    ).json()["accessToken"]

    # 2. New Buyer registers + Admin approves KYB -> Buyer sees KYB_UPDATE bell
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Trần Doanh Nghiệp Mới",
            "email": "e2e-buyer@newco.vn",
            "password": "password123",
            "companyName": "Công ty E2E Mới",
            "taxCode": "0391234567",
            "address": "Quận 1, TP.HCM",
        },
    )
    assert reg.status_code == 201
    buyer_tok = reg.json()["accessToken"]
    buyer_user_id = reg.json()["user"]["userId"]
    comp_id = reg.json()["user"]["companyId"]

    assert (
        client.patch(
            f"/api/v1/admin/companies/{comp_id}/credit",
            json={"kybStatus": "VERIFIED", "creditLimit": 40_000_000, "paymentTerms": "NET_30"},
            headers={"Authorization": f"Bearer {admin_tok}"},
        ).status_code
        == 200
    )

    notifs = client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {buyer_tok}"},
    ).json()
    assert notifs["unreadCount"] >= 1
    assert any(n["notif_type"] == "KYB_UPDATE" for n in notifs["notifications"])

    # 3. Buyer tops up Wallet 5,000,000đ via VietQR (9344566957 - TRAN THANH LUON)
    t_init = client.post(
        "/api/v1/wallet/topup/init",
        json={"amount": 5_000_000},
        headers={"Authorization": f"Bearer {buyer_tok}"},
    ).json()
    assert t_init["vietqr"]["accountNo"] == "9344566957"
    assert t_init["vietqr"]["accountName"] == "TRAN THANH LUON"

    t_conf = client.post(
        "/api/v1/wallet/topup/confirm",
        json={"topupId": t_init["topupId"]},
        headers={"Authorization": f"Bearer {buyer_tok}"},
    ).json()
    assert t_conf["newBalance"] == 5_000_000

    # 4. Net-30 Checkout -> Repay Credit via Wallet
    chk_net30 = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": comp_id,
            "userId": buyer_user_id,
            "items": [{"skuCode": "A4-DD70", "qty": 5}],
            "paymentMethod": "NET30",
        },
        headers={"Idempotency-Key": "KEY-V2-E2E-NET30"},
    ).json()
    assert chk_net30["ok"] is True

    repay = client.post(
        "/api/v1/wallet/repay-credit",
        json={"paymentMethod": "WALLET", "amount": chk_net30["grandTotal"]},
        headers={"Authorization": f"Bearer {buyer_tok}"},
    ).json()
    assert repay["usedCredit"] == 0
    assert repay["availableCredit"] == 40_000_000

    # 5. Wallet Checkout -> Buyer Cancels Order -> Full Refund & Stock Restore
    bal_before_cancel = repay["walletBalance"]
    stock_before = client.get("/api/v1/products/A4-DD70").json()["availableQty"]
    chk_wallet = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": comp_id,
            "userId": buyer_user_id,
            "items": [{"skuCode": "A4-DD70", "qty": 5}],
            "paymentMethod": "WALLET",
        },
        headers={"Idempotency-Key": "KEY-V2-E2E-WALLET"},
    ).json()
    assert chk_wallet["ok"] is True

    cancel_res = client.post(
        f"/api/v1/orders/{chk_wallet['orderId']}/cancel",
        json={"reason": "E2E test hủy đơn"},
        headers={"Authorization": f"Bearer {buyer_tok}"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["orderStatus"] == "CANCELLED_BY_BUYER"

    bal_after_cancel = client.get(
        "/api/v1/wallet/balance",
        headers={"Authorization": f"Bearer {buyer_tok}"},
    ).json()["balance"]
    assert bal_after_cancel == bal_before_cancel
    assert client.get("/api/v1/products/A4-DD70").json()["availableQty"] == stock_before

    # 6. VietQR Checkout -> Confirm Transfer -> Shop Deliver -> VAT Invoice -> Dashboards
    chk_qr = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": comp_id,
            "userId": buyer_user_id,
            "items": [{"skuCode": "A4-DD70", "qty": 5}],
            "paymentMethod": "VIETQR",
        },
        headers={"Idempotency-Key": "KEY-V2-E2E-VIETQR"},
    ).json()
    assert chk_qr["orderStatus"] == "AWAITING_PAYMENT"
    assert chk_qr["vietqr"]["accountNo"] == "9344566957"
    assert chk_qr["vietqr"]["accountName"] == "TRAN THANH LUON"

    conf_qr = client.post(
        f"/api/v1/orders/{chk_qr['orderId']}/confirm-transfer",
        json={},
    ).json()
    assert conf_qr["orderStatus"] == "CONFIRMED"

    ship_id = conf_qr["shipmentIds"][0]
    deliv = client.post(f"/api/v1/shops/SHOP-ANPHAT/shipments/{ship_id}/deliver").json()
    assert deliv["invoice"]["invoiceNumber"].startswith("HD-ANPHAT-")

    invs = client.get(f"/api/v1/orders/{chk_qr['orderId']}/invoices").json()
    assert invs["invoices"][0]["issued"] is True
    assert invs["buyer"]["taxCode"] == "0391234567"

    # Dashboards return live stats
    adm_dash = client.get(
        "/api/v1/admin/dashboard/summary",
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    sel_dash = client.get(
        "/api/v1/seller/dashboard/summary",
        headers={"Authorization": f"Bearer {shop_tok}"},
    ).json()
    assert adm_dash["totalGmv"] > 0
    assert sel_dash["shopId"] == "SHOP-ANPHAT"
    assert sel_dash["deliveredOrdersCount"] >= 1


def test_a_b_sync_fresh_seed_reset_shop_review_and_lambda_handler(v2_e2e_client):
    """Regression test for A+B sync fixes: fresh seed, demo reset, pending shops/tickets, and uploads lambda."""
    import json
    from backend.api.uploads import lambda_handler as uploads_lambda_handler
    from backend.database.seed import seed_if_empty

    client, db = v2_e2e_client

    # 1. Clear DB completely and verify seed_if_empty populates BOTH Person B and Person A tables
    db.clear_all()
    assert db.count_items("Platform_Vouchers") == 0
    assert db.count_items("B2B_Users") == 0
    seed_if_empty()
    assert db.count_items("Platform_Vouchers") > 0
    assert db.count_items("B2B_Users") >= 10
    assert db.count_items("Inventory_Stock") > 0
    assert db.count_items("Company_Addresses") >= 4

    # 2. Demo reset preserves BOTH Person B and Person A tables
    reset_resp = client.post("/api/v1/admin/demo/reset")
    assert reset_resp.status_code == 200
    assert db.count_items("Platform_Vouchers") > 0
    assert db.count_items("Customer_Wallets") > 0
    assert db.count_items("B2B_Users") >= 10
    assert db.count_items("Inventory_Stock") > 0

    # 3. Admin login + register shop via /auth/register-shop -> pendingShopsCount & Shop_Notifications
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@officehub.vn", "password": "123456"},
    ).json()["accessToken"]
    reg_shop = client.post(
        "/api/v1/auth/register-shop",
        json={
            "shopName": "Công ty VPP Đồng Bộ",
            "ownerName": "Chủ Shop Mới",
            "email": "newshop-sync@officehub.vn",
            "password": "password123",
            "taxCode": "0399887766",
            "category": "Văn phòng phẩm",
        },
    )
    assert reg_shop.status_code == 201
    new_shop_id = reg_shop.json()["shop"]["shop_id"]

    summary = client.get(
        "/api/v1/admin/dashboard/summary",
        headers={"Authorization": f"Bearer {admin_tok}"},
    ).json()
    assert summary["pendingShopsCount"] >= 1
    assert summary["openDisputesCount"] >= 1

    review = client.patch(
        f"/api/v1/admin/shops/{new_shop_id}/review",
        json={"decision": "APPROVE"},
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert review.status_code == 200
    notifs = client.get(f"/api/v1/shops/{new_shop_id}/notifications").json()
    assert notifs["unreadCount"] >= 1

    # 4. Uploads Lambda handler returns valid presigned metadata locally
    lam_res = uploads_lambda_handler(
        {"body": json.dumps({"filename": "cover.png", "category": "products"})}
    )
    assert lam_res["statusCode"] == 200
    lam_body = json.loads(lam_res["body"])
    assert "uploadUrl" in lam_body and "publicUrl" in lam_body

    # 5. Storefront shop detail endpoint returns 200 OK with shop + paginated products
    shop_res = client.get("/api/v1/shops/SHOP-ANPHAT?page=1&pageSize=8&sortBy=default")
    assert shop_res.status_code == 200
    assert shop_res.json()["shop"]["shopId"] == "SHOP-ANPHAT"
    assert len(shop_res.json()["products"]) >= 1
