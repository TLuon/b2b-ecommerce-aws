"""
Unit tests for Week 3 Person A features (Tasks A1, A2, A3):
- Static WebP media serving & upload endpoints
- Catalog pagination, sorting, and approval_status filtering
- Shop registration -> Admin review -> Active storefront flow
- Seller product creation (PENDING_REVIEW) -> Admin approval -> Public catalog visibility
"""

from __future__ import annotations

import io
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.database.seed import seed_all
from backend.database.seed_person_a import seed_all as seed_person_a_all
from backend.local_runner import create_app


@pytest.fixture()
def client():
    seed_all(reset=True)
    seed_person_a_all(reset=True)
    app = create_app()
    with TestClient(app) as c:
        yield c


def test_static_media_and_catalog_pagination(client: TestClient):
    res = client.get("/api/v1/products?page=1&pageSize=4&sortBy=price_asc")
    assert res.status_code == 200
    data = res.json()
    assert len(data["items"]) == 4
    assert data["pagination"]["page"] == 1
    assert data["pagination"]["pageSize"] == 4
    assert data["pagination"]["total"] == 10
    assert data["pagination"]["totalPages"] == 3

    prices = [p["resolvedPrice"] for p in data["items"]]
    assert prices == sorted(prices)

    first_img = data["items"][0]["imageUrl"]
    assert first_img.startswith("/static/uploads/products/")
    img_res = client.get(first_img)
    assert img_res.status_code == 200
    assert len(img_res.content) > 100


def test_upload_image_and_presigned_url(client: TestClient):
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (37, 99, 235)).save(buf, format="PNG")
    buf.seek(0)

    up_res = client.post(
        "/api/v1/uploads/image",
        data={"category": "products"},
        files={"file": ("sample.png", buf, "image/png")},
    )
    assert up_res.status_code == 200
    up_data = up_res.json()
    assert up_data["url"].startswith("/static/uploads/products/")
    assert up_data["url"].endswith(".webp")
    assert client.get(up_data["url"]).status_code == 200

    pre_res = client.post(
        "/api/v1/uploads/presigned-url",
        json={"filename": "banner.jpg", "contentType": "image/jpeg", "category": "shops"},
    )
    assert pre_res.status_code == 200
    assert pre_res.json()["uploadUrl"] == "/api/v1/uploads/image"


def test_shop_register_and_admin_review_workflow(client: TestClient):
    reg_res = client.post(
        "/api/v1/shops/register",
        json={
            "shopId": "SHOP-NEW99",
            "name": "Tân Tiến B2B Supplies",
            "taxCode": "0319998888",
            "category": "Văn phòng phẩm",
            "description": "Nhà cung cấp mới chờ duyệt",
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.json()["shop"]["status"] == "PENDING_REVIEW"

    # Not visible in public shops before approval
    pub_before = client.get("/api/v1/shops").json()
    assert all(s["shopId"] != "SHOP-NEW99" for s in pub_before["items"])

    # Admin approves the shop
    rev_res = client.patch(
        "/api/v1/admin/shops/SHOP-NEW99/review",
        headers={"X-Demo-User": "u-platform"},
        json={"decision": "APPROVE"},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["shop"]["status"] == "ACTIVE"

    pub_after = client.get("/api/v1/shops").json()
    assert any(s["shopId"] == "SHOP-NEW99" for s in pub_after["items"])


def test_seller_product_pending_and_admin_approval(client: TestClient):
    create_res = client.post(
        "/api/v1/shops/SHOP-ANPHAT/products",
        json={
            "skuCode": "PAPER-A3-80",
            "name": "Giấy A3 Double A 80gsm",
            "unit": "Thùng",
            "categoryId": "STATIONERY",
            "basePrice": 620000,
            "moq": 2,
            "orderIncrement": 1,
            "initialQty": 50,
            "imageUrl": "/static/uploads/products/A4-DD70/cover.webp",
        },
    )
    assert create_res.status_code == 201
    assert create_res.json()["product"]["approval_status"] == "PENDING_REVIEW"

    # Hidden from public catalog while PENDING_REVIEW
    pub_before = client.get("/api/v1/products?pageSize=50").json()
    assert all(p["skuCode"] != "PAPER-A3-80" for p in pub_before["items"])

    # Visible in seller's own product list
    seller_res = client.get("/api/v1/shops/SHOP-ANPHAT/products").json()
    assert any(
        p["skuCode"] == "PAPER-A3-80" and p["approvalStatus"] == "PENDING_REVIEW"
        for p in seller_res["products"]
    )

    # Admin approves SKU -> cache invalidated -> visible in public catalog
    adm_res = client.patch(
        "/api/v1/admin/products/PAPER-A3-80/review",
        headers={"X-Demo-User": "u-platform"},
        json={"decision": "APPROVE"},
    )
    assert adm_res.status_code == 200
    assert adm_res.json()["product"]["approval_status"] == "APPROVED"

    pub_after = client.get("/api/v1/products?pageSize=50").json()
    assert any(p["skuCode"] == "PAPER-A3-80" for p in pub_after["items"])
