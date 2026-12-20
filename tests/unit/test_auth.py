"""Unit & integration tests for Phase B1 (Cycle B1.2): Real JWT Auth, Buyer/Shop Registration & Live Sync."""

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
def auth_client():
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


def test_login_all_roles_and_reject_bad_password(auth_client) -> None:
    client, _db = auth_client

    accounts = [
        ("admin@officehub.vn", "PLATFORM_ADMIN", None),
        ("anphat@officehub.vn", "SHOP_OWNER", "SHOP-ANPHAT"),
        ("minhlong@officehub.vn", "SHOP_OWNER", "SHOP-MINHLONG"),
        ("hoanggia@officehub.vn", "SHOP_OWNER", "SHOP-HOANGGIA"),
        ("muahang@saoviet.vn", "REQUESTER", None),
    ]
    for email, expected_role, expected_shop in accounts:
        res = client.post("/api/v1/auth/login", json={"email": email, "password": "123456"})
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["tokenType"] == "bearer"
        assert body["accessToken"]
        assert body["user"]["role"] == expected_role
        assert body["user"]["shopId"] == expected_shop

        # Verify Bearer token works on /api/v1/auth/me
        me = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {body['accessToken']}"},
        )
        assert me.status_code == 200
        assert me.json()["user"]["email"] == email

    bad = client.post("/api/v1/auth/login", json={"email": "admin@officehub.vn", "password": "wrong"})
    assert bad.status_code == 401
    assert bad.json()["errorCode"] == "UNAUTHORIZED"


def test_register_buyer_creates_company_wallet_address_and_syncs_live_kyb(auth_client) -> None:
    client, db = auth_client

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Nguyễn Khởi Nghiệp",
            "email": "ceo@startup.vn",
            "password": "password123",
            "companyName": "Công ty TNHH Khởi Nghiệp ABC",
            "taxCode": "0391122334",
            "address": "88 Lê Lợi, Quận 1, TP.HCM",
            "phone": "0912345678",
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    token = data["accessToken"]
    company_id = data["user"]["companyId"]
    assert data["user"]["kybStatus"] == "PENDING_KYB"
    assert data["user"]["walletBalance"] == 0
    assert data["user"]["role"] == "COMP_ADMIN"

    # Default address & VAT info created
    vat_info = db.get_item("Company_Addresses", f"COMP#{company_id}", "INVOICE_INFO")
    assert vat_info is not None
    assert vat_info["tax_code"] == "0391122334"

    # Duplicate email rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Dup User",
            "email": "ceo@startup.vn",
            "password": "password123",
            "companyName": "Other Co",
            "taxCode": "0398765999",
        },
    )
    assert dup.status_code == 409

    # Admin approves KYB -> same JWT token immediately sees VERIFIED on /auth/me
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@officehub.vn", "password": "123456"},
    ).json()
    kyb_res = client.patch(
        f"/api/v1/admin/companies/{company_id}/credit",
        json={"kybStatus": "VERIFIED", "creditLimit": 50_000_000, "paymentTerms": "NET_30"},
        headers={"Authorization": f"Bearer {admin_login['accessToken']}"},
    )
    assert kyb_res.status_code == 200

    me_after = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_after.status_code == 200
    assert me_after.json()["user"]["kybStatus"] == "VERIFIED"
    assert me_after.json()["user"]["creditLimit"] == 50_000_000


def test_register_shop_pending_approval_and_change_password(auth_client) -> None:
    client, _db = auth_client

    reg_shop = client.post(
        "/api/v1/auth/register-shop",
        json={
            "shopName": "Shop Văn Phòng Mới",
            "ownerName": "Lê Chủ Shop",
            "email": "newshop@officehub.vn",
            "password": "shoppass123",
            "taxCode": "0388887777",
            "category": "Văn phòng phẩm",
            "address": "Quận 7, TP.HCM",
            "bankName": "Vietcombank",
            "bankAccountNo": "0071001234567",
            "bankAccountName": "LE CHU SHOP",
        },
    )
    assert reg_shop.status_code == 201, reg_shop.text
    shop_data = reg_shop.json()
    assert shop_data["shop"]["status"] == "PENDING_APPROVAL"
    assert shop_data["user"]["role"] == "SHOP_OWNER"
    assert shop_data["user"]["shopStatus"] == "PENDING_APPROVAL"

    # Change password using Bearer token
    token = shop_data["accessToken"]
    ch = client.post(
        "/api/v1/auth/change-password",
        json={"currentPassword": "shoppass123", "newPassword": "newpassword456"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ch.status_code == 200

    # Old password fails, new password succeeds
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "newshop@officehub.vn", "password": "shoppass123"},
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "newshop@officehub.vn", "password": "newpassword456"},
    )
    assert new_login.status_code == 200
