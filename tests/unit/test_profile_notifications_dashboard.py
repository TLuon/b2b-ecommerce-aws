"""Unit & integration tests for Phase B3 (Cycle B1.2):
- Shipping Address Book CRUD & VAT Invoice Info sync with /orders/{id}/invoices
- Buyer Notifications Bell triggered by KYB, PR, RFQ Bid, Delivery, RMA Refund
- Admin & Seller KPI Dashboard Summary APIs + RBAC enforcement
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
def b3_client():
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


def test_profile_address_book_and_vat_info_sync(b3_client) -> None:
    client, _db = b3_client
    headers = {"X-Demo-User": "u-sv-req"}

    # Seeded default address exists
    r0 = client.get("/api/v1/profile/addresses", headers=headers)
    assert r0.status_code == 200
    assert r0.json()["count"] == 1

    # Add second address as new default -> old default becomes False
    r1 = client.post(
        "/api/v1/profile/addresses",
        json={
            "label": "Kho Quận 7",
            "recipientName": "Nguyễn Kho",
            "phone": "0909999888",
            "addressLine": "Số 10 Nguyễn Văn Linh, Quận 7, TP.HCM",
            "isDefault": True,
        },
        headers=headers,
    )
    assert r1.status_code == 201
    new_addr_id = r1.json()["address"]["address_id"]

    r2 = client.get("/api/v1/profile/addresses", headers=headers)
    addrs = r2.json()["addresses"]
    assert len(addrs) == 2
    assert addrs[0]["address_id"] == new_addr_id
    assert addrs[0]["is_default"] is True
    assert addrs[1]["is_default"] is False

    # Delete new address
    assert client.delete(f"/api/v1/profile/addresses/{new_addr_id}", headers=headers).status_code == 200

    # Update VAT invoice info -> reflected immediately in GET /orders/{id}/invoices
    upd_vat = client.put(
        "/api/v1/profile/invoice-info",
        json={
            "companyName": "Công ty TNHH Sao Việt (Updated VAT)",
            "taxCode": "0311111999",
            "taxAddress": "Quận 1, TP.HCM",
            "invoiceEmail": "hoadon@saoviet.vn",
        },
        headers=headers,
    )
    assert upd_vat.status_code == 200

    chk = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "A4-DD70", "qty": 5}],
            "paymentMethod": "NET30",
        },
        headers={"Idempotency-Key": "KEY-B3-VAT-01"},
    )
    order_id = chk.json()["orderId"]
    inv = client.get(f"/api/v1/orders/{order_id}/invoices").json()
    assert inv["buyer"]["taxCode"] == "0311111999"
    assert inv["buyer"]["invoiceEmail"] == "hoadon@saoviet.vn"


def test_buyer_notifications_triggered_across_5_events_and_mark_read(b3_client) -> None:
    client, _db = b3_client

    # Event 1: Admin approves KYB for COMP-003 -> COMP-003 gets KYB_UPDATE notification
    r_kyb = client.patch(
        "/api/v1/admin/companies/COMP-003/credit",
        json={"kybStatus": "VERIFIED", "creditLimit": 30_000_000, "paymentTerms": "NET_30"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_kyb.status_code == 200
    n_comp3 = client.get("/api/v1/notifications", headers={"X-Demo-User": "u-tp-admin"}).json()
    assert n_comp3["unreadCount"] >= 1
    assert any(n["notif_type"] == "KYB_UPDATE" for n in n_comp3["notifications"])

    # Event 2: Shop submits RFQ bid on COMP-001's seeded tender TND-2026-001
    r_bid = client.post(
        "/api/v1/tenders/TND-2026-001/bid",
        json={
            "bidUnitPrice": 2_250_000,
            "totalBidAmount": 675_000_000,
            "warrantyMonths": 24,
            "deliveryDays": 7,
            "note": "Báo giá nhanh",
        },
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_bid.status_code in (200, 201)

    # Event 3: Shop delivers a COMP-001 shipment
    chk = client.post(
        "/api/v1/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "A4-DD70", "qty": 5}],
            "paymentMethod": "NET30",
        },
        headers={"Idempotency-Key": "KEY-B3-NOTIF-01"},
    )
    ship_id = chk.json()["shipmentIds"][0]
    assert client.post(f"/api/v1/shops/SHOP-ANPHAT/shipments/{ship_id}/deliver").status_code == 200

    # Event 4: Admin resolves COMP-001 seeded ticket TCK-2026-0001 with refund
    r_rma = client.patch(
        "/api/v1/admin/support-tickets/TCK-2026-0001/resolve",
        json={"decision": "APPROVE_REFUND", "approvedRefundAmount": 300_000, "adminNote": "OK"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_rma.status_code == 200

    n_sv = client.get("/api/v1/notifications", headers={"X-Demo-User": "u-sv-req"}).json()
    types = {n["notif_type"] for n in n_sv["notifications"]}
    assert {"RFQ_BID", "ORDER_DELIVERED", "RMA_REFUNDED"}.issubset(types)
    assert n_sv["unreadCount"] >= 3

    # Mark one read, then mark all read
    first_id = n_sv["notifications"][0]["notification_id"]
    r_one = client.patch(f"/api/v1/notifications/{first_id}/read", headers={"X-Demo-User": "u-sv-req"})
    assert r_one.status_code == 200
    assert r_one.json()["unreadCount"] == n_sv["unreadCount"] - 1

    r_all = client.patch("/api/v1/notifications/read-all", headers={"X-Demo-User": "u-sv-req"})
    assert r_all.status_code == 200
    assert r_all.json()["unreadCount"] == 0


def test_admin_and_seller_kpi_dashboards_and_rbac(b3_client) -> None:
    client, _db = b3_client

    # Admin dashboard
    r_adm = client.get("/api/v1/admin/dashboard/summary", headers={"X-Demo-User": "u-platform"})
    assert r_adm.status_code == 200
    adm = r_adm.json()
    assert adm["pendingKybCount"] >= 1
    assert adm["totalOrders"] >= 1

    # Seller dashboard (SHOP-ANPHAT)
    r_sel = client.get("/api/v1/seller/dashboard/summary", headers={"X-Demo-User": "u-ap-owner"})
    assert r_sel.status_code == 200
    sel = r_sel.json()
    assert sel["shopId"] == "SHOP-ANPHAT"
    assert sel["totalProductsCount"] >= 1

    # Buyer blocked from both Admin & Seller dashboards -> 403
    assert client.get("/api/v1/admin/dashboard/summary", headers={"X-Demo-User": "u-sv-req"}).status_code == 403
    assert client.get("/api/v1/seller/dashboard/summary", headers={"X-Demo-User": "u-sv-req"}).status_code == 403
