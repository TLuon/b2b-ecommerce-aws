"""Unit tests for Phase B2.2 — In-App Chat Buyer <-> Shop (FR-55..56, TC-15)."""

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

from backend.api.chat import router as chat_router
from backend.common.errors import AppError
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all


@pytest.fixture()
def chat_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    seed_all(reset=True, db=db, cache=cache)

    app = FastAPI()

    @app.exception_handler(AppError)
    async def _err(_req: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    app.include_router(chat_router)
    with TestClient(app) as client:
        yield client, db

    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_list_seeded_conversation_and_unread_count(chat_client):
    client, _ = chat_client

    r = client.get("/api/v1/chat/conversations", headers={"X-Demo-User": "u-sv-req"})
    assert r.status_code == 200
    convs = r.json()["conversations"]
    assert len(convs) == 1
    assert convs[0]["conversationId"] == "CONV#COMP-001#SHOP-ANPHAT"
    assert convs[0]["unreadCount"] == 1  # Seeded shop reply is unread


def test_tc15_two_way_chat_with_sku_ref_and_mark_read(chat_client):
    client, _ = chat_client

    # Buyer sends stock inquiry with skuRef
    r_buyer = client.post(
        "/api/v1/chat/messages",
        json={
            "shopId": "SHOP-ANPHAT",
            "messageText": "Cho em hỏi 100 thùng A4-DD70 có xuất hóa đơn VAT trong ngày không?",
            "skuRef": "A4-DD70",
        },
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_buyer.status_code == 201
    assert r_buyer.json()["message"]["sender_id"] == "BUYER"

    # Shop An Phat sees 1 unread message from buyer
    shop_convs = client.get("/api/v1/chat/conversations", headers={"X-Demo-User": "u-ap-owner"}).json()["conversations"]
    assert shop_convs[0]["unreadCount"] == 1

    # Shop replies immediately
    time.sleep(0.005)
    r_shop = client.post(
        "/api/v1/chat/messages",
        json={
            "companyId": "COMP-001",
            "messageText": "Dạ có ạ, hóa đơn GTGT xuất tự động ngay khi giao hàng thành công!",
            "skuRef": "A4-DD70",
        },
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_shop.status_code == 201
    assert r_shop.json()["message"]["sender_id"] == "SHOP"

    # Buyer fetches messages with mark_read=true -> chronological order & unreadCount becomes 0
    r_hist = client.get(
        "/api/v1/chat/conversations/COMP-001__SHOP-ANPHAT/messages",
        params={"mark_read": "true"},
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r_hist.status_code == 200
    msgs = r_hist.json()["messages"]
    assert len(msgs) == 4
    assert msgs[-2]["sender_id"] == "BUYER"
    assert msgs[-1]["sender_id"] == "SHOP"

    buyer_convs = client.get("/api/v1/chat/conversations", headers={"X-Demo-User": "u-sv-req"}).json()["conversations"]
    assert buyer_convs[0]["unreadCount"] == 0


def test_chat_authorization_blocks_other_company_and_other_shop(chat_client):
    client, _ = chat_client

    # COMP-002 buyer cannot read COMP-001 conversation -> 403
    r_other_buyer = client.get(
        "/api/v1/chat/conversations/COMP-001__SHOP-ANPHAT/messages",
        headers={"X-Demo-User": "u-bm-req"},
    )
    assert r_other_buyer.status_code == 403
    assert r_other_buyer.json()["errorCode"] == "FORBIDDEN"

    # SHOP-MINHLONG owner cannot read SHOP-ANPHAT conversation -> 403
    r_other_shop = client.get(
        "/api/v1/chat/conversations/COMP-001__SHOP-ANPHAT/messages",
        headers={"X-Demo-User": "u-ml-owner"},
    )
    assert r_other_shop.status_code == 403
    assert r_other_shop.json()["errorCode"] == "FORBIDDEN"

    # PLATFORM_ADMIN cannot mutate participant unread state via PATCH /read -> 403
    r_admin_read = client.patch(
        "/api/v1/chat/conversations/COMP-001__SHOP-ANPHAT/read",
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_admin_read.status_code == 403

    # Back-to-back burst messages never overwrite each other even in the same millisecond
    for i in range(5):
        r_m = client.post(
            "/api/v1/chat/messages",
            json={"shopId": "SHOP-ANPHAT", "messageText": f"Burst message #{i}"},
            headers={"X-Demo-User": "u-sv-req"},
        )
        assert r_m.status_code == 201
    hist = client.get(
        "/api/v1/chat/conversations/COMP-001__SHOP-ANPHAT/messages",
        headers={"X-Demo-User": "u-sv-req"},
    ).json()["messages"]
    assert len(hist) == 7  # 2 seeded + 5 burst messages, zero overwrites
