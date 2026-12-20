"""Unit & integration tests for Phase B2 (Cycle B1.2):
- Wallet Top-up via VietQR (Vietcombank 9344566957 - TRAN THANH LUON)
- Net-30 Credit Repayment (WALLET & VIETQR)
- Buyer Order Cancel (Saga C3 -> C2 -> C1) & shipping guard
- Paginated GET /orders & VAT Invoices API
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
def fin_client():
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


def test_wallet_topup_via_vietqr_and_idempotent_confirm(fin_client) -> None:
    client, _db = fin_client

    bal_before = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-req"}).json()
    assert "creditSummary" in bal_before

    init_res = client.post(
        "/api/v1/wallet/topup/init",
        json={"amount": 3_000_000},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert init_res.status_code == 201, init_res.text
    init_body = init_res.json()
    assert init_body["vietqr"]["bankId"] == "vietcombank"
    assert init_body["vietqr"]["accountNo"] == "9344566957"
    assert init_body["vietqr"]["accountName"] == "TRAN THANH LUON"
    assert "TRAN%20THANH%20LUON" in init_body["vietqr"]["vietqrUrl"]

    topup_id = init_body["topupId"]
    conf1 = client.post(
        "/api/v1/wallet/topup/confirm",
        json={"topupId": topup_id, "gatewayRef": "VCB-TEST-001"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert conf1.status_code == 200
    assert conf1.json()["newBalance"] == bal_before["balance"] + 3_000_000

    # Second confirm is idempotent -> does not double credit
    conf2 = client.post(
        "/api/v1/wallet/topup/confirm",
        json={"topupId": topup_id},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert conf2.status_code == 200
    assert conf2.json()["idempotentReplay"] is True
    assert conf2.json()["newBalance"] == bal_before["balance"] + 3_000_000


def test_net30_credit_repayment_via_wallet_and_vietqr(fin_client) -> None:
    client, _db = fin_client

    # Place a NET30 order so COMP-001 has used_credit > 0
    chk = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "A4-DD70", "qty": 10}],
            "paymentMethod": "NET30",
        },
        headers={"Idempotency-Key": "KEY-B2-NET30-01"},
    )
    assert chk.status_code == 200 and chk.json()["ok"] is True
    grand_total = chk.json()["grandTotal"]

    bal = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-appr"}).json()
    used_before = bal["creditSummary"]["usedCredit"]
    assert used_before >= grand_total

    # Repay half using WALLET
    part1 = grand_total // 2
    r1 = client.post(
        "/api/v1/wallet/repay-credit",
        json={"paymentMethod": "WALLET", "amount": part1},
        headers={"X-Demo-User": "u-sv-appr"},
    )
    assert r1.status_code == 200, r1.text
    assert r1.json()["usedCredit"] == used_before - part1

    # Repay remaining using VIETQR
    remaining = r1.json()["usedCredit"]
    r_init = client.post(
        "/api/v1/wallet/repay-credit/init",
        json={"amount": remaining},
        headers={"X-Demo-User": "u-sv-appr"},
    )
    assert r_init.status_code == 201
    assert r_init.json()["vietqr"]["accountNo"] == "9344566957"
    assert r_init.json()["vietqr"]["accountName"] == "TRAN THANH LUON"

    r2 = client.post(
        "/api/v1/wallet/repay-credit",
        json={"paymentMethod": "VIETQR", "repayId": r_init.json()["repayId"]},
        headers={"X-Demo-User": "u-sv-appr"},
    )
    assert r2.status_code == 200
    assert r2.json()["usedCredit"] == 0
    assert r2.json()["availableCredit"] == r2.json()["creditLimit"]


def test_cancel_order_saga_refunds_wallet_restores_stock_and_blocks_in_transit(fin_client) -> None:
    client, _db = fin_client

    bal_before = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-appr"}).json()["balance"]
    prod_before = client.get("/api/v1/products/A4-DD70").json()["availableQty"]

    chk = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "A4-DD70", "qty": 10}],
            "paymentMethod": "WALLET",
        },
        headers={"Idempotency-Key": "KEY-B2-CANCEL-01"},
    )
    assert chk.status_code == 200 and chk.json()["ok"] is True
    order_id = chk.json()["orderId"]

    # Cancel before shipping -> wallet refunded, stock restored, shop notified
    cancel_res = client.post(
        f"/api/v1/orders/{order_id}/cancel",
        json={"reason": "Đặt nhầm số lượng"},
        headers={"X-Demo-User": "u-sv-appr"},
    )
    assert cancel_res.status_code == 200, cancel_res.text
    assert cancel_res.json()["orderStatus"] == "CANCELLED_BY_BUYER"
    assert "SHOP-ANPHAT" in cancel_res.json()["notifiedShops"]

    bal_after = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-appr"}).json()["balance"]
    prod_after = client.get("/api/v1/products/A4-DD70").json()["availableQty"]
    assert bal_after == bal_before
    assert prod_after == prod_before

    # Place another order, move shipment to IN_TRANSIT -> cancel must be blocked with 409
    chk2 = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "A4-DD70", "qty": 5}],
            "paymentMethod": "NET30",
        },
        headers={"Idempotency-Key": "KEY-B2-CANCEL-02"},
    )
    order_id2 = chk2.json()["orderId"]
    ship_id = chk2.json()["shipmentIds"][0]
    client.patch(
        f"/api/v1/shops/SHOP-ANPHAT/shipments/{ship_id}/status",
        json={"status": "IN_TRANSIT"},
    )
    blocked = client.post(
        f"/api/v1/orders/{order_id2}/cancel",
        json={"reason": "Muốn hủy muộn"},
        headers={"X-Demo-User": "u-sv-appr"},
    )
    assert blocked.status_code == 409
    assert blocked.json()["errorCode"] == "ORDER_CANNOT_CANCEL"


def test_orders_pagination_and_vat_invoices_api(fin_client) -> None:
    client, _db = fin_client

    chk = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "A4-DD70", "qty": 5}],
            "paymentMethod": "NET30",
        },
        headers={"Idempotency-Key": "KEY-B2-INV-01"},
    )
    assert chk.status_code == 200
    order_id = chk.json()["orderId"]
    ship_id = chk.json()["shipmentIds"][0]

    # Shop delivers shipment -> generates VAT invoice number
    deliv = client.post(f"/api/v1/shops/SHOP-ANPHAT/shipments/{ship_id}/deliver")
    assert deliv.status_code == 200

    # Paginated list
    lst = client.get("/api/v1/orders", params={"companyId": "COMP-001", "page": 1, "pageSize": 1})
    assert lst.status_code == 200
    assert len(lst.json()["orders"]) == 1
    assert lst.json()["pagination"]["pageSize"] == 1
    assert lst.json()["pagination"]["totalItems"] >= 1

    # VAT invoices endpoint
    inv = client.get(f"/api/v1/orders/{order_id}/invoices")
    assert inv.status_code == 200
    body = inv.json()
    assert body["buyer"]["taxCode"] == "0311111111"
    assert len(body["invoices"]) == 1
    first_inv = body["invoices"][0]
    assert first_inv["issued"] is True
    assert first_inv["invoiceNumber"].startswith("HD-ANPHAT-")
    assert first_inv["seller"]["shopId"] == "SHOP-ANPHAT"
    assert len(first_inv["items"]) == 1
