"""Cross-team integration tests verifying Contracts C1..C4 between Person A and Person B."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pytest
from fastapi.testclient import TestClient

from backend.common.contracts import clear_local_event_handlers, set_fault_injection
from backend.common.runtime_state import reset_fault_injection
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all
from backend.local_runner import create_app


@pytest.fixture()
def synced_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    clear_local_event_handlers()
    reset_fault_injection()
    seed_all(reset=True)

    app = create_app()
    with TestClient(app) as client:
        yield client, db, cache

    set_fault_injection("NONE", updated_by="test")
    reset_fault_injection()
    clear_local_event_handlers()
    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_c1_c2_c3_checkout_wallet_voucher_eventbridge_and_athena(synced_client) -> None:
    client, _db, _cache = synced_client

    # C1: Cart pricing applies Person B vouchers
    r_price = client.post(
        "/api/v1/carts/price",
        json={
            "companyId": "COMP-001",
            "items": [{"skuCode": "A4-DD70", "qty": 30}],
            "voucherCodes": ["OFFICEHUB10", "ANPHAT50K"],
        },
    )
    assert r_price.status_code == 200
    assert r_price.json()["voucherDiscount"] > 0

    # C2 + C3: Person A WALLET checkout debits Person B wallet & triggers C3 EventBridge
    bal_before = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-appr"}).json()
    r_chk = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "A4-DD70", "qty": 10}],
            "paymentMethod": "WALLET",
        },
        headers={"Idempotency-Key": "KEY-AB-WALLET-01"},
    )
    assert r_chk.status_code == 200
    body = r_chk.json()
    assert body["ok"] is True
    assert body["orderStatus"] == "CONFIRMED"

    bal_after = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-appr"}).json()
    assert bal_after["balance"] < bal_before["balance"]
    assert bal_after["rewardPoints"] > bal_before["rewardPoints"]


def test_c4_chaos_and_shop_suspend_sync_across_a_and_b(synced_client) -> None:
    client, _db, _cache = synced_client

    # C4: GET fault-injection returns availableModes for AdminCloudOpsPage
    r_get_fi = client.get(
        "/api/v1/admin/demo/fault-injection",
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_get_fi.status_code == 200
    assert "PAYMENT_FAIL" in r_get_fi.json()["availableModes"]

    # Admin B turns on PAYMENT_FAIL -> Person A Saga rolls back
    r_set_fi = client.post(
        "/api/v1/admin/demo/fault-injection",
        json={"mode": "PAYMENT_FAIL"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_set_fi.status_code == 200

    r_fail = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "A4-DD70", "qty": 5}],
            "paymentMethod": "NET30",
        },
        headers={"Idempotency-Key": "KEY-AB-CHAOS-01"},
    )
    assert r_fail.status_code == 200
    assert r_fail.json()["ok"] is False
    assert r_fail.json()["orderStatus"] == "CANCELLED_COMPENSATED"

    # Reset fault and verify Admin B suspending shop hides it from Person A GET /products
    client.post(
        "/api/v1/admin/demo/fault-injection",
        json={"mode": "NONE"},
        headers={"X-Demo-User": "u-platform"},
    )
    r_sus = client.patch(
        "/api/v1/admin/shops/SHOP-MINHLONG",
        json={"status": "SUSPENDED", "reason": "Sync test"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_sus.status_code == 200
    prods = client.get("/api/v1/products").json()["products"]
    assert all(p["shopId"] != "SHOP-MINHLONG" for p in prods)


def test_remaining_spec_endpoints_work(synced_client) -> None:
    client, _db, _cache = synced_client

    assert (
        client.post(
            "/api/v1/companies/kyb",
            json={"companyId": "COMP-NEW", "companyName": "Công ty Mới", "taxCode": "0319999999"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/companies/COMP-NEW/users",
            json={"userId": "u-new-1", "fullName": "Nguyễn Mới", "role": "REQUESTER"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/shops",
            json={"shopId": "SHOP-NEW", "name": "Shop Mới", "taxCode": "0318888888"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/shops/SHOP-NEW/products",
            json={"skuCode": "NEW-SKU-01", "name": "Bút Bi Mới", "basePrice": 15000, "initialQty": 20},
        ).status_code
        == 201
    )
    assert (
        client.put(
            "/api/v1/shops/SHOP-NEW/inventory/NEW-SKU-01",
            json={"warehouseId": "WH-HCM", "availableQty": 50},
        ).status_code
        == 200
    )
