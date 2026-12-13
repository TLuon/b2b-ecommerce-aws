"""Unit tests for Phase B3.1 — AI Semantic Search, Procurement Copilot & Recommendations (TC-16)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from backend.api.ai_copilot import router as ai_router
from backend.api.vouchers import apply_vouchers
from backend.common.contracts import register_voucher_handler
from backend.common.errors import AppError
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all


@pytest.fixture()
def ai_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    seed_all(reset=True, db=db, cache=cache)
    register_voucher_handler(apply_vouchers)

    app = FastAPI()

    @app.exception_handler(AppError)
    async def _err(_req: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    app.include_router(ai_router)
    with TestClient(app) as client:
        yield client, db

    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_ai_semantic_search_matches_vietnamese_intent_and_hides_suspended_shop(ai_client):
    client, db = ai_client

    r = client.post("/api/v1/ai/search", json={"query": "Setup phòng in ấn và giấy tờ"})
    assert r.status_code == 200
    body = r.json()
    skus = {item["skuCode"] for item in body["results"]}
    assert "PRN-HP404DN" in skus
    assert "TONER-HP78A" in skus
    assert "A4-DD70" in skus
    assert any(b["bundleId"] == "COMBO-PRINT-SETUP" for b in body["relatedBundles"])

    # Suspend SHOP-MINHLONG -> its SKUs disappear from AI search results (FR-11)
    shop_ml = db.get_item("Shops", "SHOP#SHOP-MINHLONG", "PROFILE")
    shop_ml["status"] = "SUSPENDED"
    db.put_item("Shops", shop_ml)

    r_after = client.post("/api/v1/ai/search", json={"query": "may in va giay in"})
    skus_after = {item["skuCode"] for item in r_after.json()["results"]}
    assert "PRN-HP404DN" not in skus_after
    assert "A4-DD70" in skus_after


def test_tc16_procurement_copilot_20m_budget_15_staff_moq_compliant(ai_client):
    client, _ = ai_client

    r = client.post(
        "/api/v1/ai/procurement-copilot",
        json={"prompt": "Ngân sách 20 triệu mua đồ setup cho 15 nhân viên mới"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r.status_code == 200
    data = r.json()

    assert data["parsedIntent"]["budget"] == 20_000_000
    assert data["parsedIntent"]["headcount"] == 15
    assert data["estimatedTotal"] <= 20_000_000
    assert data["estimatedTotal"] > 0
    assert len(data["groupedByShop"]) >= 2  # Multi-shop combo
    assert len(data["oneClickCartPayload"]) == len(data["recommendedItems"])
    assert len(data["suggestedVouchers"]) >= 1

    # Every recommended item strictly obeys FR-21 MOQ & order_increment
    for item in data["recommendedItems"]:
        assert item["qty"] >= item["moq"]
        assert (item["qty"] - item["moq"]) % item["orderIncrement"] == 0


def test_frequently_bought_together_and_cdp_for_you_recommendations(ai_client):
    client, db = ai_client

    r_bundles = client.get("/api/v1/recommendations/frequently-bought-together")
    assert r_bundles.status_code == 200
    assert r_bundles.json()["count"] == 3

    r_filtered = client.get("/api/v1/recommendations/frequently-bought-together", params={"sku_code": "PRN-HP404DN"})
    assert r_filtered.json()["count"] == 1
    assert r_filtered.json()["bundles"][0]["bundleId"] == "COMBO-PRINT-SETUP"

    # Inject SAFETY viewing behavior for COMP-001 -> For-You prioritizes SAFETY items
    now = int(time.time())
    db.put_item(
        "Customer_Behavior_Events",
        {
            "pk": "COMP#COMP-001",
            "sk": f"EVT#{now}#HELMET-SAFE",
            "event_type": "VIEW",
            "category_id": "SAFETY",
            "sku_code": "HELMET-SAFE",
            "ttl_retention": now + 90 * 86400,
        },
    )
    r_for_you = client.get("/api/v1/recommendations/for-you", headers={"X-Demo-User": "u-sv-req"})
    assert r_for_you.status_code == 200
    recs = r_for_you.json()["recommendations"]
    assert recs[0]["skuCode"] == "HELMET-SAFE"
    assert recs[0]["affinityScore"] > 0


def test_ai_review_hardening_decimal_budgets_no_false_positive_and_stock_cap(ai_client):
    client, db = ai_client

    # Decimal budgets & dot-separated VND parse accurately
    r_dec1 = client.post("/api/v1/ai/procurement-copilot", json={"prompt": "Ngân sách 20.5 triệu cho 15 người"})
    assert r_dec1.status_code == 200
    assert r_dec1.json()["parsedIntent"]["budget"] == 20_500_000

    r_dec2 = client.post("/api/v1/ai/procurement-copilot", json={"prompt": "Ngân sách 15,5tr setup văn phòng"})
    assert r_dec2.status_code == 200
    assert r_dec2.json()["parsedIntent"]["budget"] == 15_500_000

    r_vnd = client.post("/api/v1/ai/procurement-copilot", json={"prompt": "Setup văn phòng với 20.000.000đ"})
    assert r_vnd.status_code == 200
    assert r_vnd.json()["parsedIntent"]["budget"] == 20_000_000

    # 'ghế chính hãng' must NOT falsely match 'PRINTING' via substring 'in' inside 'chinh'
    r_search = client.post("/api/v1/ai/search", json={"query": "ghế chính hãng"})
    assert r_search.status_code == 200
    assert "PRINTING" not in r_search.json()["detectedCategories"]
    assert "FURNITURE" in r_search.json()["detectedCategories"]

    # Copilot caps recommended qty to live stock_qty (e.g. CHAIR-ERGO reduced to 4)
    chair = db.get_item("Products_Catalog", "PROD#CHAIR-ERGO", "SKU#CHAIR-ERGO")
    chair["stock_qty"] = 4
    db.put_item("Products_Catalog", chair)
    r_cap = client.post("/api/v1/ai/procurement-copilot", json={"prompt": "Ngân sách 50 triệu cho 15 nhân viên mới"})
    chair_item = next(i for i in r_cap.json()["recommendedItems"] if i["skuCode"] == "CHAIR-ERGO")
    assert chair_item["qty"] <= 4
