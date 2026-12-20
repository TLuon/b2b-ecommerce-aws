"""Unit tests for Phase B0 (Cycle B1.2) foundation: security, pagination, tables, VietQR & auth seed."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pytest

from backend.common.config import get_settings
from backend.common.errors import UnauthorizedError
from backend.common.pagination import paginate_list
from backend.common.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from backend.common.vietqr import generate_vietqr_payload
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all
from backend.database.tables import ALL_TABLES, EXTENDED_TABLES, PERSON_B_TABLES


def test_b0_config_security_password_and_jwt() -> None:
    cfg = get_settings()
    assert cfg.vietqr_bank_id == "vietcombank"
    assert cfg.vietqr_account_no == "9344566957"
    assert cfg.vietqr_account_name == "TRAN THANH LUON"
    assert cfg.jwt_expire_minutes == 1440

    hashed = hash_password("Secret@123")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("Secret@123", hashed) is True
    assert verify_password("WrongPass", hashed) is False

    token = create_access_token(
        {"sub": "u-platform", "role": "PLATFORM_ADMIN", "company_id": "PLATFORM"},
        expires_minutes=10,
    )
    claims = decode_access_token(token)
    assert claims["sub"] == "u-platform"
    assert claims["role"] == "PLATFORM_ADMIN"

    # Tampered signature must fail
    tampered = token[:-4] + ("AAAA" if token[-4:] != "AAAA" else "BBBB")
    with pytest.raises(UnauthorizedError):
        decode_access_token(tampered)

    # Expired token must fail
    expired = create_access_token({"sub": "u-platform"}, expires_minutes=-1)
    with pytest.raises(UnauthorizedError):
        decode_access_token(expired)


def test_b0_pagination_helper() -> None:
    data = list(range(1, 26))
    p1 = paginate_list(data, page=1, page_size=10)
    assert p1["items"] == list(range(1, 11))
    assert p1["pagination"] == {
        "page": 1,
        "pageSize": 10,
        "totalItems": 25,
        "totalPages": 3,
        "hasPrev": False,
        "hasNext": True,
    }

    p3 = paginate_list(data, page=3, page_size=10)
    assert p3["items"] == [21, 22, 23, 24, 25]
    assert p3["pagination"]["hasPrev"] is True
    assert p3["pagination"]["hasNext"] is False

    empty = paginate_list([], page=1, page_size=12)
    assert empty["items"] == []
    assert empty["pagination"]["totalItems"] == 0
    assert empty["pagination"]["totalPages"] == 0
    assert empty["pagination"]["hasPrev"] is False
    assert empty["pagination"]["hasNext"] is False


def test_b0_extended_tables_and_vietqr_3_purposes() -> None:
    assert len(PERSON_B_TABLES) == 11
    for tbl in ("Buyer_Notifications", "Company_Addresses", "Wallet_Topups"):
        assert tbl in EXTENDED_TABLES
        assert tbl in ALL_TABLES
    assert EXTENDED_TABLES["Wallet_Topups"].ttl_attr == "expires_at"

    # VietQR across ORDER_PAYMENT, WALLET_TOPUP, CREDIT_REPAY
    qr_order = generate_vietqr_payload("O-20261217-0001", 1_500_000)
    assert qr_order["bankId"] == "vietcombank"
    assert qr_order["accountNo"] == "9344566957"
    assert qr_order["accountName"] == "TRAN THANH LUON"
    assert qr_order["memo"] == "DH-O-20261217-0001"
    assert "vietcombank-9344566957-compact2.png" in qr_order["vietqrUrl"]
    assert "TRAN%20THANH%20LUON" in qr_order["vietqrUrl"]

    qr_topup = generate_vietqr_payload(
        "TOPUP-001",
        5_000_000,
        memo_override="TOPUP-COMP001-AB12",
        purpose="WALLET_TOPUP",
    )
    assert qr_topup["purpose"] == "WALLET_TOPUP"
    assert qr_topup["memo"] == "TOPUP-COMP001-AB12"
    assert "addInfo=TOPUP-COMP001-AB12" in qr_topup["vietqrUrl"]

    qr_repay = generate_vietqr_payload(
        "REPAY-001",
        10_000_000,
        memo_override="REPAY-COMP001-XY99",
        purpose="CREDIT_REPAY",
    )
    assert qr_repay["purpose"] == "CREDIT_REPAY"
    assert qr_repay["memo"] == "REPAY-COMP001-XY99"


def test_b0_seed_auth_emails_and_company_addresses() -> None:
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    try:
        seed_all(reset=True)
        users = db.scan("B2B_Users")
        assert len(users) == 10
        emails = {u["email"] for u in users}
        assert "admin@officehub.vn" in emails
        assert "anphat@officehub.vn" in emails
        assert "minhlong@officehub.vn" in emails
        assert "hoanggia@officehub.vn" in emails
        assert "muahang@saoviet.vn" in emails
        for u in users:
            assert verify_password("123456", u["password_hash"]) is True

        # Verify default shipping address & VAT invoice info
        sv_addr = db.get_item("Company_Addresses", "COMP#COMP-001", "ADDR#ADDR-SV-01")
        sv_vat = db.get_item("Company_Addresses", "COMP#COMP-001", "INVOICE_INFO")
        assert sv_addr is not None and sv_addr["is_default"] is True
        assert sv_vat is not None and sv_vat["tax_code"] == "0311111111"

        # Verify Wallet_Topups TTL filtering
        db.put_item(
            "Wallet_Topups",
            {
                "pk": "COMP#COMP-001",
                "sk": "TOPUP#EXPIRED",
                "amount": 1_000_000,
                "expires_at": int(time.time()) - 10,
            },
        )
        assert db.get_item("Wallet_Topups", "COMP#COMP-001", "TOPUP#EXPIRED") is None
    finally:
        reset_db_singleton(None)
        reset_cache_singleton(None)
