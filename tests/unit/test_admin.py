"""Unit tests for Phase B3.3 — Platform Admin (KYB Live-Unlock, Shop Cache, Payout, Chaos Panel)."""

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

from backend.api.admin import router as admin_router
from backend.api.flash_sales import get_or_set_products_cache
from backend.api.tenders import router as tenders_router
from backend.api.vouchers import router as vouchers_router
from backend.common.contracts import get_fault_injection
from backend.common.errors import AppError
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all


@pytest.fixture()
def admin_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    seed_all(reset=True, db=db, cache=cache)

    app = FastAPI()

    @app.exception_handler(AppError)
    async def _err(_req: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    app.include_router(admin_router)
    app.include_router(tenders_router)
    app.include_router(vouchers_router)
    with TestClient(app) as client:
        yield client, db, cache

    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_admin_kyb_approval_live_unlocks_comp003_across_b0_b2_b3(admin_client):
    client, _, _ = admin_client
    tender_payload = {
        "title": "Gói thầu 100 thùng giấy A4 sau khi được duyệt KYB",
        "category": "STATIONERY",
        "targetQty": 100,
        "maxBudget": 35_000_000,
        "deliveryDeadline": "2027-03-01",
    }

    # Before KYB approval: u-tp-admin (COMP-003) is blocked with 403 COMPANY_NOT_VERIFIED
    r_before = client.post("/api/v1/tenders", json=tender_payload, headers={"X-Demo-User": "u-tp-admin"})
    assert r_before.status_code == 403
    assert r_before.json()["errorCode"] == "COMPANY_NOT_VERIFIED"

    # Non-admin tries approving KYB -> 403 FORBIDDEN
    r_forb = client.patch(
        "/api/v1/admin/companies/COMP-003/credit",
        json={"kybStatus": "VERIFIED", "creditLimit": 50_000_000, "paymentTerms": "NET_30"},
        headers={"X-Demo-User": "u-sv-admin"},
    )
    assert r_forb.status_code == 403

    # Platform Admin approves COMP-003 -> 200 OK
    r_ok = client.patch(
        "/api/v1/admin/companies/COMP-003/credit",
        json={"kybStatus": "VERIFIED", "creditLimit": 50_000_000, "paymentTerms": "NET_30"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["company"]["kyb_status"] == "VERIFIED"
    assert r_ok.json()["company"]["credit_limit"] == 50_000_000

    # Immediately after approval: u-tp-admin can open a B2B tender -> 201 Created
    r_after = client.post("/api/v1/tenders", json=tender_payload, headers={"X-Demo-User": "u-tp-admin"})
    assert r_after.status_code == 201


def test_admin_suspend_shop_invalidates_catalog_cache_and_hides_vouchers(admin_client):
    client, _, cache = admin_client

    # Warm catalog cache
    get_or_set_products_cache("all", lambda: [{"sku": "A4-DD70"}], cache=cache)
    assert cache.get_json("catalog:products:all") is not None

    # Admin suspends SHOP-ANPHAT -> clears catalog cache and hides An Phat vouchers (FR-11)
    r = client.patch(
        "/api/v1/admin/shops/SHOP-ANPHAT",
        json={"status": "SUSPENDED", "commissionRate": 0.055},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r.status_code == 200
    assert r.json()["cacheInvalidatedKeys"] >= 1
    assert cache.get_json("catalog:products:all") is None

    vouchers = client.get("/api/v1/vouchers").json()["shopVouchers"]
    assert all(v["shop_id"] != "SHOP-ANPHAT" for v in vouchers)


def test_admin_settlement_payout_and_chaos_fault_injection(admin_client):
    client, _, _ = admin_client

    # List settlements
    r_list = client.get("/api/v1/admin/settlements", headers={"X-Demo-User": "u-platform"})
    assert r_list.status_code == 200
    assert r_list.json()["count"] == 2
    assert r_list.json()["summary"]["totalNetPayout"] == 16_552_800 + 8_178_000

    # Disburse An Phat settlement -> PAID_OUT
    r_pay = client.post(
        "/api/v1/admin/settlements/SETTLE-AP-O-20261129-0001/payout",
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_pay.status_code == 200
    assert r_pay.json()["settlement"]["status"] == "PAID_OUT"
    assert r_pay.json()["payoutReference"].startswith("PAYOUT-")

    # Second payout attempt -> 409 OPTIMISTIC_LOCK_CONFLICT (no double disbursement)
    r_dup = client.post(
        "/api/v1/admin/settlements/SETTLE-AP-O-20261129-0001/payout",
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["errorCode"] == "OPTIMISTIC_LOCK_CONFLICT"

    # Chaos Engineering fault injection panel
    r_f_forb = client.post(
        "/api/v1/admin/demo/fault-injection",
        json={"mode": "PAYMENT_FAIL"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_f_forb.status_code == 403

    r_f_set = client.post(
        "/api/v1/admin/demo/fault-injection",
        json={"mode": "PAYMENT_FAIL"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_f_set.status_code == 200
    assert r_f_set.json()["mode"] == "PAYMENT_FAIL"
    assert get_fault_injection() == "PAYMENT_FAIL"

    r_f_get = client.get("/api/v1/admin/demo/fault-injection", headers={"X-Demo-User": "u-platform"})
    assert r_f_get.status_code == 200
    assert r_f_get.json()["mode"] == "PAYMENT_FAIL"


def test_admin_cannot_lower_credit_limit_below_committed_credit(admin_client):
    client, db, _ = admin_client

    # Simulate COMP-001 having 40,000,000 committed credit (used + locked)
    comp1 = db.get_item("B2B_Companies", "COMP#COMP-001", "PROFILE")
    comp1["used_credit"] = 30_000_000
    comp1["locked_credit"] = 10_000_000
    db.put_item("B2B_Companies", comp1)

    r_bad = client.patch(
        "/api/v1/admin/companies/COMP-001/credit",
        json={"creditLimit": 25_000_000},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_bad.status_code == 422
    assert r_bad.json()["errorCode"] == "VALIDATION_ERROR"
