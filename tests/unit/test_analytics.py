"""Unit tests for Phase B3.2 — CDP Clickstream Tracking (TTL 90d) & Athena SQL Analytics (TC-18)."""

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

from backend.api.analytics import TTL_90_DAYS_SECONDS, router as analytics_router
from backend.common.errors import AppError
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all


@pytest.fixture()
def analytics_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    seed_all(reset=True, db=db, cache=cache)

    app = FastAPI()

    @app.exception_handler(AppError)
    async def _err(_req: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    app.include_router(analytics_router)
    with TestClient(app) as client:
        yield client, db

    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_cdp_event_tracking_sets_90_day_ttl(analytics_client):
    client, db = analytics_client
    before = int(time.time())

    r = client.post(
        "/api/v1/analytics/events",
        json={
            "eventType": "ADD_CART",
            "skuCode": "A4-DD70",
            "shopId": "SHOP-ANPHAT",
            "categoryId": "STATIONERY",
            "metadata": {"qty": 10},
        },
        headers={"X-Demo-User": "u-sv-req"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["recorded"] is True
    assert body["ttlRetention"] >= before + TTL_90_DAYS_SECONDS - 5

    stored = db.query("Customer_Behavior_Events", "COMP#COMP-001", sk_prefix="EVT#")
    assert len(stored) == 1
    assert stored[0]["event_type"] == "ADD_CART"
    assert stored[0]["sku_code"] == "A4-DD70"


def test_tc18_athena_sql_query_returns_3_shops_revenue_and_blocks_mutations(analytics_client):
    client, _ = analytics_client

    # Non-admin blocked from sample queries and Athena SQL -> 403
    r_forb_s = client.get("/api/v1/admin/analytics/sample-queries", headers={"X-Demo-User": "u-sv-req"})
    assert r_forb_s.status_code == 403
    r_forb_q = client.post(
        "/api/v1/admin/analytics/athena-query",
        json={"query": "SELECT * FROM parquet_orders"},
        headers={"X-Demo-User": "u-ap-owner"},
    )
    assert r_forb_q.status_code == 403

    # Admin fetches 4 sample SQL templates
    r_samples = client.get("/api/v1/admin/analytics/sample-queries", headers={"X-Demo-User": "u-platform"})
    assert r_samples.status_code == 200
    assert len(r_samples.json()["queries"]) == 4

    # TC-18: Execute revenue breakdown query across 3 shops
    sql = (
        "SELECT shop_id, COUNT(order_id) AS total_orders, SUM(total_amount) AS revenue "
        "FROM parquet_orders WHERE created_date >= '2026-11-01' "
        "GROUP BY shop_id ORDER BY revenue DESC;"
    )
    r_q = client.post(
        "/api/v1/admin/analytics/athena-query",
        json={"query": sql},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_q.status_code == 200
    data = r_q.json()
    assert data["queryExecutionId"].startswith("ath-exec-")
    assert data["rowCount"] == 3
    assert data["executionTimeMs"] >= 1
    assert data["dataScannedMb"] > 0

    by_shop = {row["shop_id"]: row for row in data["results"]}
    assert by_shop["SHOP-ANPHAT"]["revenue"] == 182_400_000
    assert by_shop["SHOP-MINHLONG"]["revenue"] == 215_600_000
    assert by_shop["SHOP-HOANGGIA"]["revenue"] == 340_900_000

    # Mutating SQL rejected -> 422 VALIDATION_ERROR
    r_drop = client.post(
        "/api/v1/admin/analytics/athena-query",
        json={"query": "DROP TABLE parquet_orders"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_drop.status_code == 422
    assert r_drop.json()["errorCode"] == "VALIDATION_ERROR"
