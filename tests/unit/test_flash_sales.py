"""Unit tests for Phase B1.3 — Flash Sale Concurrency (TC-17) & Catalog Cache Helper (C4)."""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from backend.api.flash_sales import (
    claim_flash_sale_quota,
    get_or_set_products_cache,
    invalidate_products_cache,
    router as flash_router,
)
from backend.common.authz import resolve_user_from_headers
from backend.common.errors import AppError, FlashSaleSoldOutError
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all


@pytest.fixture()
def flash_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    seed_all(reset=True, db=db, cache=cache)

    app = FastAPI()

    @app.exception_handler(AppError)
    async def _err(_req: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    app.include_router(flash_router)
    with TestClient(app) as client:
        yield client, db, cache

    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_list_active_flash_sales_returns_seeded_campaigns(flash_client):
    client, _, _ = flash_client

    r = client.get("/api/v1/flash-sales/active")
    assert r.status_code == 200
    body = r.json()
    assert len(body["campaigns"]) == 2

    by_id = {c["campaignId"]: c for c in body["campaigns"]}
    assert by_id["FLASH-GOLD-01"]["remainingQty"] == 10
    assert by_id["FLASH-GOLD-01"]["countdownSeconds"] > 0
    assert by_id["FLASH-GOLD-02"]["remainingQty"] == 50


def test_tc17_flash_sale_50_concurrent_threads_for_10_slots(flash_client):
    _, db, cache = flash_client
    buyer = resolve_user_from_headers(x_demo_user="u-sv-req")

    def attempt(_idx: int):
        try:
            res = claim_flash_sale_quota("FLASH-GOLD-01", "INK-CAN325", 1, buyer, db=db, cache=cache)
            return ("OK", res["latencyMs"])
        except FlashSaleSoldOutError as exc:
            return ("SOLD_OUT", exc.details["latencyMs"])

    with ThreadPoolExecutor(max_workers=50) as pool:
        outcomes = list(pool.map(attempt, range(50)))

    succeeded = [o for o in outcomes if o[0] == "OK"]
    sold_out = [o for o in outcomes if o[0] == "SOLD_OUT"]

    assert len(succeeded) == 10
    assert len(sold_out) == 40
    assert cache.get_quota("flash:FLASH-GOLD-01:INK-CAN325") == 0
    # Verify DB remaining_qty converged to 0 as well
    db_rec = db.get_item("Flash_Sale_Campaigns", "FLASH#FLASH-GOLD-01", "SKU#SHOP-MINHLONG#INK-CAN325")
    assert db_rec["remaining_qty"] == 0
    # Verify RAM rejection speed is well under 5ms
    assert max(lat for _, lat in sold_out) < 5.0


def test_upcoming_flash_sale_is_not_active_and_cannot_be_claimed(flash_client):
    client, db, cache = flash_client
    import time

    now = int(time.time())
    db.put_item(
        "Flash_Sale_Campaigns",
        {
            "pk": "FLASH#FLASH-FUTURE-01",
            "sk": "SKU#SHOP-ANPHAT#CLIP-32",
            "campaign_id": "FLASH-FUTURE-01",
            "title": "Flash Sale Tương Lai",
            "shop_id": "SHOP-ANPHAT",
            "sku_code": "CLIP-32",
            "product_name": "Kẹp bướm 32mm",
            "original_price": 28_000,
            "flash_price": 19_000,
            "total_quota": 20,
            "remaining_qty": 20,
            "redis_quota_key": "flash:FLASH-FUTURE-01:CLIP-32",
            "starts_at": now + 3600,
            "ends_at": now + 7200,
            "status": "ACTIVE",
        },
    )
    cache.set_quota("flash:FLASH-FUTURE-01:CLIP-32", 20)

    r_list = client.get("/api/v1/flash-sales/active")
    assert all(c["campaignId"] != "FLASH-FUTURE-01" for c in r_list.json()["campaigns"])

    r_claim = client.post(
        "/api/v1/flash-sales/FLASH-FUTURE-01/claim",
        json={"skuCode": "CLIP-32", "qty": 1},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_claim.status_code == 422
    assert r_claim.json()["errorCode"] == "VALIDATION_ERROR"


def test_flash_sale_claim_http_and_kyb_guard(flash_client):
    client, _, _ = flash_client

    # Unverified COMP-003 -> 403 COMPANY_NOT_VERIFIED
    r_kyb = client.post(
        "/api/v1/flash-sales/FLASH-GOLD-01/claim",
        json={"skuCode": "INK-CAN325", "qty": 1},
        headers={"X-Demo-User": "u-tp-admin"},
    )
    assert r_kyb.status_code == 403
    assert r_kyb.json()["errorCode"] == "COMPANY_NOT_VERIFIED"

    # Verified buyer claims all 10 slots -> 200 OK; 11th request -> 422 FLASH_SALE_SOLD_OUT
    r_ok = client.post(
        "/api/v1/flash-sales/FLASH-GOLD-01/claim",
        json={"skuCode": "INK-CAN325", "qty": 10},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["remainingQty"] == 0

    r_out = client.post(
        "/api/v1/flash-sales/FLASH-GOLD-01/claim",
        json={"skuCode": "INK-CAN325", "qty": 1},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_out.status_code == 422
    assert r_out.json()["errorCode"] == "FLASH_SALE_SOLD_OUT"


def test_catalog_cache_helper_hit_miss_and_invalidation(flash_client):
    _, _, cache = flash_client
    loader_calls = {"count": 0}

    def load_products():
        loader_calls["count"] += 1
        return [{"sku": "A4-DD70", "price": 330_000}]

    # First call: cache miss -> calls loader
    data1, hit1, _ = get_or_set_products_cache("all", load_products, cache=cache)
    assert hit1 is False
    assert loader_calls["count"] == 1
    assert data1[0]["sku"] == "A4-DD70"

    # Second call: cache hit -> does NOT call loader
    data2, hit2, lat2 = get_or_set_products_cache("all", load_products, cache=cache)
    assert hit2 is True
    assert loader_calls["count"] == 1
    assert data2 == data1
    assert lat2 < 5.0

    # Invalidate -> next call misses and reloads
    cleared = invalidate_products_cache(cache=cache)
    assert cleared >= 1
    _, hit3, _ = get_or_set_products_cache("all", load_products, cache=cache)
    assert hit3 is False
    assert loader_calls["count"] == 2
