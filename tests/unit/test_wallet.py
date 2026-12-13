"""Unit tests for Phase B1.2 — Customer Wallet, Optimistic Lock, Idempotency & TC-14 (Contract C2)."""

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

from backend.api.wallet import (
    credit_loyalty_points,
    debit_wallet,
    refund_wallet,
    router as wallet_router,
)
from backend.common.contracts import (
    WalletRefundRequest,
    credit_loyalty_points_contract,
    refund_wallet_contract,
    register_wallet_handlers,
)
from backend.common.errors import AppError
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all


@pytest.fixture()
def wallet_client():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    seed_all(reset=True, db=db, cache=cache)
    register_wallet_handlers(
        debit_fn=debit_wallet,
        refund_fn=refund_wallet,
        loyalty_fn=credit_loyalty_points,
    )

    app = FastAPI()

    @app.exception_handler(AppError)
    async def _err(_req: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    app.include_router(wallet_router)
    with TestClient(app) as client:
        yield client, db

    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_get_wallet_balance_returns_seeded_balances_and_tiers(wallet_client):
    client, _ = wallet_client

    r1 = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-req"})
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["companyId"] == "COMP-001"
    assert d1["balance"] == 5_000_000
    assert d1["rewardPoints"] == 1_500
    assert d1["membershipTier"] == "GOLD"
    assert d1["tierDiscountPct"] == 1.5

    r2 = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-bm-req"})
    assert r2.status_code == 200
    assert r2.json()["balance"] == 1_200_000
    assert r2.json()["membershipTier"] == "SILVER"


def test_wallet_pay_debit_idempotency_insufficient_and_kyb_guard(wallet_client):
    client, _ = wallet_client

    # Pay 1,000,000 VND with Idempotency-Key -> called 3 times, debited only ONCE
    payload = {"orderId": "O-20261201-0010", "amount": 1_000_000}
    headers = {"X-Demo-User": "u-sv-req", "Idempotency-Key": "IDEM-PAY-001"}

    r1 = client.post("/api/v1/wallet/pay", json=payload, headers=headers)
    r2 = client.post("/api/v1/wallet/pay", json=payload, headers=headers)
    r3 = client.post("/api/v1/wallet/pay", json=payload, headers=headers)

    assert r1.status_code == 200
    assert r1.json() == r2.json() == r3.json()
    assert r1.json()["newBalance"] == 4_000_000

    # Verify wallet balance and ledger transaction count
    bal = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-req"}).json()
    assert bal["balance"] == 4_000_000
    assert bal["version"] == 2
    assert len(bal["transactions"]) == 1
    assert bal["transactions"][0]["txn_type"] == "DEBIT"

    # Insufficient balance -> 422 INSUFFICIENT_WALLET_BALANCE
    r_low = client.post(
        "/api/v1/wallet/pay",
        json={"orderId": "O-20261201-0011", "amount": 9_000_000},
        headers={"X-Demo-User": "u-sv-req", "Idempotency-Key": "IDEM-PAY-LOW"},
    )
    assert r_low.status_code == 422
    assert r_low.json()["errorCode"] == "INSUFFICIENT_WALLET_BALANCE"

    # Unverified KYB company COMP-003 -> 403 COMPANY_NOT_VERIFIED
    r_kyb = client.post(
        "/api/v1/wallet/pay",
        json={"orderId": "O-20261201-0012", "amount": 100_000},
        headers={"X-Demo-User": "u-tp-admin", "Idempotency-Key": "IDEM-PAY-KYB"},
    )
    assert r_kyb.status_code == 403
    assert r_kyb.json()["errorCode"] == "COMPANY_NOT_VERIFIED"


def test_wallet_optimistic_lock_conflict_returns_409(wallet_client):
    client, _ = wallet_client

    # First payment advances version from 1 -> 2
    r1 = client.post(
        "/api/v1/wallet/pay",
        json={"orderId": "O-LOCK-1", "amount": 200_000, "expectedVersion": 1},
        headers={"X-Demo-User": "u-sv-req", "Idempotency-Key": "IDEM-LOCK-1"},
    )
    assert r1.status_code == 200
    assert r1.json()["newBalance"] == 4_800_000

    # Second concurrent payment still passes stale expectedVersion=1 -> 409 WALLET_CONFLICT
    r2 = client.post(
        "/api/v1/wallet/pay",
        json={"orderId": "O-LOCK-2", "amount": 200_000, "expectedVersion": 1},
        headers={"X-Demo-User": "u-sv-req", "Idempotency-Key": "IDEM-LOCK-2"},
    )
    assert r2.status_code == 409
    assert r2.json()["errorCode"] == "WALLET_CONFLICT"

    # Balance untouched after rejected stale write
    bal = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-req"}).json()
    assert bal["balance"] == 4_800_000


def test_tc14_instant_refund_and_loyalty_tier_upgrade_via_contract_c2(wallet_client):
    client, _ = wallet_client

    # TC-14: Admin dispute refund of 500,000 VND via Contract C2 (idempotent across retries)
    req = WalletRefundRequest(
        company_id="COMP-001",
        order_id="O-20261129-0001",
        amount=500_000,
        idempotency_key="TICKET_REFUND#TCK-2026-0001",
        reason="Bồi thường khiếu nại TCK-2026-0001",
    )
    rf1 = refund_wallet_contract(req)
    rf2 = refund_wallet_contract(req)
    assert rf1 == rf2
    assert rf1.new_balance == 5_500_000

    # Loyalty points upgrade: COMP-002 starts at 450 pts (SILVER); 60M VND order adds +600 pts -> 1,050 pts (GOLD)
    loyalty = credit_loyalty_points_contract("COMP-002", "O-20261201-LOY1", 60_000_000)
    assert loyalty["pointsEarned"] == 600
    assert loyalty["totalPoints"] == 1_050
    assert loyalty["membershipTier"] == "GOLD"
    assert loyalty["tierDiscountPct"] == 1.5

    # Idempotent replay does not double-credit loyalty points
    loyalty_replay = credit_loyalty_points_contract("COMP-002", "O-20261201-LOY1", 60_000_000)
    assert loyalty_replay["totalPoints"] == 1_050

    # Verify via API
    bal2 = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-bm-req"}).json()
    assert bal2["rewardPoints"] == 1_050
    assert bal2["membershipTier"] == "GOLD"


def test_wallet_admin_requires_company_id_and_ledger_millisecond_ordering(wallet_client):
    client, _ = wallet_client

    # PLATFORM_ADMIN without ?company_id -> 422 VALIDATION_ERROR (no fake COMP#PLATFORM wallet)
    r_missing = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-platform"})
    assert r_missing.status_code == 422
    assert r_missing.json()["errorCode"] == "VALIDATION_ERROR"

    # PLATFORM_ADMIN with ?company_id=COMP-001 -> 200 OK
    r_ok = client.get(
        "/api/v1/wallet/balance",
        params={"company_id": "COMP-001"},
        headers={"X-Demo-User": "u-platform"},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["companyId"] == "COMP-001"

    # Debit then instant refund -> ledger SK uses 13-digit ms and sorts newest first
    import time

    r_pay = client.post(
        "/api/v1/wallet/pay",
        json={"orderId": "O-ORD-SEQ", "amount": 300_000},
        headers={"X-Demo-User": "u-sv-req", "Idempotency-Key": "IDEM-SEQ-1"},
    )
    assert r_pay.status_code == 200
    time.sleep(0.005)
    refund_wallet_contract(
        WalletRefundRequest(
            company_id="COMP-001",
            order_id="O-ORD-SEQ",
            amount=300_000,
            idempotency_key="REFUND-SEQ-1",
        )
    )

    txns = client.get("/api/v1/wallet/balance", headers={"X-Demo-User": "u-sv-req"}).json()["transactions"]
    assert len(txns) == 2
    assert txns[0]["txn_type"] == "REFUND"
    assert txns[1]["txn_type"] == "DEBIT"
