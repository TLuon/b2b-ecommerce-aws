"""Unit tests for Phase B2.1 — Reverse Auction B2B Tenders (FR-50..52, TC-13, Contract C4)."""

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

from backend.api.tenders import router as tenders_router
from backend.common.errors import AppError
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all


@pytest.fixture()
def tender_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    seed_all(reset=True, db=db, cache=cache)

    app = FastAPI()

    @app.exception_handler(AppError)
    async def _err(_req: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    app.include_router(tenders_router)
    with TestClient(app) as client:
        yield client, db

    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_list_and_get_seeded_tender(tender_client):
    client, _ = tender_client

    r_list = client.get("/api/v1/tenders")
    assert r_list.status_code == 200
    assert r_list.json()["count"] == 1

    r_det = client.get("/api/v1/tenders/TND-2026-001")
    assert r_det.status_code == 200
    body = r_det.json()
    assert body["tender"]["max_budget"] == 800_000_000
    assert len(body["bids"]) == 1
    assert body["bids"][0]["shop_id"] == "SHOP-HOANGGIA"
    assert body["bids"][0]["total_bid_amount"] == 720_000_000


def test_create_tender_verified_ok_and_pending_kyb_blocked(tender_client):
    client, _ = tender_client
    payload = {
        "title": "Cần cung cấp 500 thùng giấy A4 Double A cho quý 1/2027",
        "category": "STATIONERY",
        "targetQty": 500,
        "maxBudget": 140_000_000,
        "deliveryDeadline": "2027-02-20",
        "requirements": "Giấy nhập khẩu Thái Lan 70gsm, giao tại HCM và HN",
    }

    # Unverified COMP-003 -> 403 COMPANY_NOT_VERIFIED
    r_kyb = client.post("/api/v1/tenders", json=payload, headers={"X-Demo-User": "u-tp-admin"})
    assert r_kyb.status_code == 403
    assert r_kyb.json()["errorCode"] == "COMPANY_NOT_VERIFIED"

    # Verified COMP-001 -> 201 Created
    r_ok = client.post("/api/v1/tenders", json=payload, headers={"X-Demo-User": "u-sv-req"})
    assert r_ok.status_code == 201
    assert r_ok.json()["status"] == "OPEN_BIDDING"
    assert r_ok.json()["tenderId"].startswith("TND-")


def test_submit_bid_ranking_budget_validation_and_suspended_shop(tender_client):
    client, db = tender_client

    # Exceeding maxBudget (800tr) -> 422 VALIDATION_ERROR
    r_over = client.post(
        "/api/v1/tenders/TND-2026-001/bid",
        json={
            "bidUnitPrice": 3_000_000,
            "totalBidAmount": 900_000_000,
            "warrantyMonths": 24,
            "deliveryDays": 12,
        },
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_over.status_code == 422
    assert r_over.json()["errorCode"] == "VALIDATION_ERROR"

    # Competitive lower bid (700tr) from SHOP-ANPHAT -> ranks first in comparison table
    r_bid = client.post(
        "/api/v1/tenders/TND-2026-001/bid",
        json={
            "bidUnitPrice": 2_333_333,
            "totalBidAmount": 700_000_000,
            "warrantyMonths": 24,
            "deliveryDays": 12,
            "note": "Ưu đãi chiết khấu số lượng lớn",
        },
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_bid.status_code == 200
    assert r_bid.json()["bidId"] == "BID-SHOP-ANPHAT"

    det = client.get("/api/v1/tenders/TND-2026-001").json()
    assert det["tender"]["bids_count"] == 2
    assert det["bids"][0]["shop_id"] == "SHOP-ANPHAT"
    assert det["bids"][1]["shop_id"] == "SHOP-HOANGGIA"

    # Suspended shop cannot submit bid -> 422 SHOP_NOT_ACTIVE
    shop_ml = db.get_item("Shops", "SHOP#SHOP-MINHLONG", "PROFILE")
    shop_ml["status"] = "SUSPENDED"
    db.put_item("Shops", shop_ml)
    r_susp = client.post(
        "/api/v1/tenders/TND-2026-001/bid",
        json={
            "bidUnitPrice": 2_300_000,
            "totalBidAmount": 690_000_000,
            "warrantyMonths": 24,
            "deliveryDays": 10,
        },
        headers={"X-Demo-User": "u-ml-owner"},
    )
    assert r_susp.status_code == 422
    assert r_susp.json()["errorCode"] == "SHOP_NOT_ACTIVE"


def test_tc13_award_tender_creates_order_via_contract_c4_and_blocks_conflicts(tender_client):
    client, db = tender_client

    # Another company (COMP-002) cannot award COMP-001's tender -> 403 FORBIDDEN
    r_other = client.post(
        "/api/v1/tenders/TND-2026-001/award",
        json={"shopId": "SHOP-HOANGGIA"},
        headers={"X-Demo-User": "u-bm-req"},
    )
    assert r_other.status_code == 403
    assert r_other.json()["errorCode"] == "FORBIDDEN"

    # Owner (COMP-001) awards tender to SHOP-HOANGGIA -> 200 OK & Order created in B2B_Orders
    r_award = client.post(
        "/api/v1/tenders/TND-2026-001/award",
        json={"shopId": "SHOP-HOANGGIA"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_award.status_code == 200
    data = r_award.json()
    assert data["status"] == "AWARDED"
    assert data["awardedShopId"] == "SHOP-HOANGGIA"
    assert data["totalAmount"] == 720_000_000

    # Verify order persisted via Contract C4
    order = db.get_item("B2B_Orders", f"ORDER#{data['orderId']}", "META")
    assert order is not None
    assert order["order_status"] == "CONFIRMED_FROM_TENDER"
    assert order["total_amount"] == 720_000_000
    assert order["warranty_months"] == 36
    assert order["delivery_days"] == 10

    # Re-awarding the same tender -> 409 OPTIMISTIC_LOCK_CONFLICT
    r_again = client.post(
        "/api/v1/tenders/TND-2026-001/award",
        json={"shopId": "SHOP-HOANGGIA"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_again.status_code == 409
    assert r_again.json()["errorCode"] == "OPTIMISTIC_LOCK_CONFLICT"


def test_award_tender_blocks_suspended_shop(tender_client):
    client, db = tender_client
    shop_hg = db.get_item("Shops", "SHOP#SHOP-HOANGGIA", "PROFILE")
    shop_hg["status"] = "SUSPENDED"
    db.put_item("Shops", shop_hg)

    r_susp = client.post(
        "/api/v1/tenders/TND-2026-001/award",
        json={"shopId": "SHOP-HOANGGIA"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_susp.status_code == 422
    assert r_susp.json()["errorCode"] == "SHOP_NOT_ACTIVE"
