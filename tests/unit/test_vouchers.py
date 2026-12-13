"""Unit tests for Phase B1.1 — Multi-tier Vouchers (FR-30, TC-12, Contract C1)."""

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

from backend.api.vouchers import apply_vouchers, increment_voucher_usage, router as vouchers_router
from backend.common.contracts import (
    CartLineItemDTO,
    VoucherApplyRequest,
    apply_vouchers_contract,
    register_voucher_handler,
)
from backend.common.errors import AppError
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all


@pytest.fixture()
def voucher_client():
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

    app.include_router(vouchers_router)
    with TestClient(app) as client:
        yield client, db

    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_list_vouchers_returns_seeded_platform_and_shop(voucher_client):
    client, _ = voucher_client

    r = client.get("/api/v1/vouchers")
    assert r.status_code == 200
    body = r.json()
    assert len(body["platformVouchers"]) == 2
    assert len(body["shopVouchers"]) == 3
    assert {v["code"] for v in body["platformVouchers"]} == {"OFFICEHUB10", "FREESHIP50"}

    r_shop = client.get("/api/v1/vouchers", params={"shop_id": "SHOP-ANPHAT"})
    assert r_shop.status_code == 200
    assert [v["code"] for v in r_shop.json()["shopVouchers"]] == ["ANPHAT50K"]


def test_create_shop_voucher_rbac_duplicate_and_suspended(voucher_client):
    client, _ = voucher_client
    payload = {
        "code": "anphat200k",
        "discount_type": "FIXED_AMOUNT",
        "discount_value": 200_000,
        "min_order_value": 4_000_000,
        "usage_limit": 50,
    }

    # SHOP-ANPHAT owner creates voucher -> 201
    r_ok = client.post(
        "/api/v1/shops/SHOP-ANPHAT/vouchers",
        json=payload,
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_ok.status_code == 201
    assert r_ok.json()["voucher"]["code"] == "ANPHAT200K"

    # Duplicate code -> 409 OPTIMISTIC_LOCK_CONFLICT
    r_dup = client.post(
        "/api/v1/shops/SHOP-ANPHAT/vouchers",
        json=payload,
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["errorCode"] == "OPTIMISTIC_LOCK_CONFLICT"

    # Other shop owner (Minh Long) tries creating for An Phat -> 403 FORBIDDEN
    r_other = client.post(
        "/api/v1/shops/SHOP-ANPHAT/vouchers",
        json={**payload, "code": "HACK100K"},
        headers={"X-Demo-User": "u-ml-owner"},
    )
    assert r_other.status_code == 403
    assert r_other.json()["errorCode"] == "FORBIDDEN"

    # Buyer tries creating shop voucher -> 403 FORBIDDEN
    r_buyer = client.post(
        "/api/v1/shops/SHOP-ANPHAT/vouchers",
        json={**payload, "code": "BUYER100K"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_buyer.status_code == 403

    # Suspended shop -> 422 SHOP_NOT_ACTIVE
    r_susp = client.post(
        "/api/v1/shops/SHOP-TEST-SUSPENDED/vouchers",
        json={**payload, "code": "SUSP50K"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_susp.status_code == 422
    assert r_susp.json()["errorCode"] == "SHOP_NOT_ACTIVE"


def test_tc12_stacking_platform_and_shop_vouchers_with_cap(voucher_client):
    client, _ = voucher_client
    # Multi-shop cart: An Phat (10 x 313,500 = 3,135,000) + Minh Long (2 x 1,250,000 = 2,500,000)
    # Subtotal = 5,635,000
    # Shop voucher ANPHAT50K -> -50,000 (remaining = 5,585,000 >= 5,000,000)
    # Platform voucher OFFICEHUB10 (10% = 558,500 -> capped at 500,000)
    # Total discount = 550,000 -> final = 5,085,000
    req_body = {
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
    }

    r = client.post("/api/v1/vouchers/preview", json=req_body)
    assert r.status_code == 200
    data = r.json()
    assert data["subtotal_before_vouchers"] == 5_635_000
    assert data["shop_discount_total"] == 50_000
    assert data["platform_discount_total"] == 500_000
    assert data["total_discount"] == 550_000
    assert data["final_payable_amount"] == 5_085_000
    assert len(data["applied_vouchers"]) == 2

    # Same call via Contract C1 (how Person A calls Person B)
    c1_res = apply_vouchers_contract(
        VoucherApplyRequest(
            company_id="COMP-001",
            items=[
                CartLineItemDTO(
                    shop_id="SHOP-ANPHAT",
                    sku_code="A4-DD70",
                    qty=10,
                    unit_price=313_500,
                    line_subtotal=3_135_000,
                ),
                CartLineItemDTO(
                    shop_id="SHOP-MINHLONG",
                    sku_code="TONER-HP78A",
                    qty=2,
                    unit_price=1_250_000,
                    line_subtotal=2_500_000,
                ),
            ],
            platform_voucher_code="OFFICEHUB10",
            shop_voucher_codes={"SHOP-ANPHAT": "ANPHAT50K"},
        )
    )
    assert c1_res.final_payable_amount == 5_085_000


def test_voucher_validation_errors_min_order_expired_and_usage_limit(voucher_client):
    client, db = voucher_client

    # Below min_order_value (5,000,000 for OFFICEHUB10)
    r_min = client.post(
        "/api/v1/vouchers/preview",
        json={
            "company_id": "COMP-001",
            "items": [
                {
                    "shop_id": "SHOP-ANPHAT",
                    "sku_code": "A4-DD70",
                    "qty": 5,
                    "unit_price": 330_000,
                    "line_subtotal": 1_650_000,
                }
            ],
            "platform_voucher_code": "OFFICEHUB10",
        },
    )
    assert r_min.status_code == 422
    assert r_min.json()["errorCode"] == "VOUCHER_INVALID"

    # Unknown voucher
    r_bad = client.post(
        "/api/v1/vouchers/preview",
        json={
            "company_id": "COMP-001",
            "items": [
                {
                    "shop_id": "SHOP-ANPHAT",
                    "sku_code": "A4-DD70",
                    "qty": 5,
                    "unit_price": 330_000,
                    "line_subtotal": 1_650_000,
                }
            ],
            "platform_voucher_code": "NO_SUCH_CODE",
        },
    )
    assert r_bad.status_code == 422
    assert r_bad.json()["errorCode"] == "VOUCHER_INVALID"

    # Usage limit exhausted after increment_voucher_usage
    db.put_item(
        "Platform_Vouchers",
        {
            "pk": "VOUCHER#ONEUSE",
            "sk": "RULE",
            "code": "ONEUSE",
            "scope": "PLATFORM",
            "discount_type": "FIXED_AMOUNT",
            "discount_value": 10_000,
            "min_order_value": 100_000,
            "max_discount_cap": 10_000,
            "usage_limit": 1,
            "used_count": 0,
            "status": "ACTIVE",
            "valid_until": int(time.time()) + 3600,
        },
    )
    increment_voucher_usage(platform_code="ONEUSE", db=db)
    r_exhausted = client.post(
        "/api/v1/vouchers/preview",
        json={
            "company_id": "COMP-001",
            "items": [
                {
                    "shop_id": "SHOP-ANPHAT",
                    "sku_code": "A4-DD70",
                    "qty": 5,
                    "unit_price": 330_000,
                    "line_subtotal": 1_650_000,
                }
            ],
            "platform_voucher_code": "ONEUSE",
        },
    )
    assert r_exhausted.status_code == 422
    assert r_exhausted.json()["errorCode"] == "VOUCHER_INVALID"


def test_suspended_shop_voucher_blocked_and_camelcase_payload_supported(voucher_client):
    client, db = voucher_client
    from backend.api.vouchers import CreateShopVoucherRequest, create_shop_voucher
    from backend.common.authz import resolve_user_from_headers
    from backend.common.errors import ForbiddenError

    # CamelCase payload works seamlessly for Frontend integration
    r_camel = client.post(
        "/api/v1/shops/SHOP-ANPHAT/vouchers",
        json={
            "code": "CAMEL10P",
            "discountType": "PERCENT",
            "discountValue": 10,
            "minOrderValue": 2_000_000,
            "maxDiscountCap": 300_000,
            "usageLimit": 25,
            "validDays": 15,
        },
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_camel.status_code == 201
    assert r_camel.json()["voucher"]["code"] == "CAMEL10P"

    # Service-level RBAC blocks direct Python call by buyer
    buyer = resolve_user_from_headers(x_demo_user="u-sv-req")
    with pytest.raises(ForbiddenError):
        create_shop_voucher(
            "SHOP-ANPHAT",
            CreateShopVoucherRequest(code="DIRECT1", discount_type="FIXED_AMOUNT", discount_value=10_000),
            buyer,
            db=db,
        )

    # FR-11: Suspending SHOP-ANPHAT hides its vouchers and blocks applying them
    shop_ap = db.get_item("Shops", "SHOP#SHOP-ANPHAT", "PROFILE")
    shop_ap["status"] = "SUSPENDED"
    db.put_item("Shops", shop_ap)

    listed = client.get("/api/v1/vouchers").json()["shopVouchers"]
    assert all(v["shop_id"] != "SHOP-ANPHAT" for v in listed)

    r_blocked = client.post(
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
                }
            ],
            "shop_voucher_codes": {"SHOP-ANPHAT": "ANPHAT50K"},
        },
    )
    assert r_blocked.status_code == 422
    assert r_blocked.json()["errorCode"] == "SHOP_NOT_ACTIVE"
