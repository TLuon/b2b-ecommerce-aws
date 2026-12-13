"""Phase B0 acceptance test suite verifying all 6 foundation groups from v.docs/B/B0.md."""

from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pytest
from fastapi.testclient import TestClient

from backend.common.authz import (
    DEMO_USERS,
    Role,
    require_roles,
    require_verified_kyb,
    resolve_user_from_headers,
)
from backend.common.contracts import (
    CartLineItemDTO,
    OrderConfirmedEvent,
    TenderAwardOrderRequest,
    VoucherApplyRequest,
    WalletDebitRequest,
    WalletRefundRequest,
    apply_vouchers_contract,
    clear_local_event_handlers,
    create_order_from_tender_contract,
    debit_wallet_contract,
    get_fault_injection,
    publish_event,
    refund_wallet_contract,
    register_local_event_handler,
    set_fault_injection,
)
from backend.common.errors import (
    CompanyNotVerifiedError,
    ForbiddenError,
    OptimisticLockConflictError,
    ValidationError,
)
from backend.database.client import (
    LocalSQLiteClient,
    reset_db_singleton,
    run_idempotent,
)
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all
from backend.database.tables import PERSON_B_TABLES
from backend.local_runner import create_app


@pytest.fixture()
def isolated_env():
    """Provide isolated in-memory SQLite DB and memory CacheClient per test."""
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    clear_local_event_handlers()
    yield db, cache
    clear_local_event_handlers()
    reset_db_singleton(None)
    reset_cache_singleton(None)


# ----------------------------------------------------------------------
# Group 1: Table Schema Registry (11 Person B tables + oh-dev- prefix)
# ----------------------------------------------------------------------
def test_person_b_table_schemas():
    expected_tables = {
        "Platform_Vouchers",
        "Shop_Vouchers",
        "Customer_Wallets",
        "Wallet_Transactions",
        "Flash_Sale_Campaigns",
        "B2B_Tenders",
        "Tender_Bids",
        "Chat_Messages",
        "Support_Tickets",
        "Customer_Behavior_Events",
        "Idempotency_Records",
    }
    assert set(PERSON_B_TABLES.keys()) == expected_tables
    assert len(PERSON_B_TABLES) == 11

    for base_name, schema in PERSON_B_TABLES.items():
        assert schema.owner == "B"
        assert schema.physical_name == f"oh-dev-{base_name}"

    assert PERSON_B_TABLES["Customer_Behavior_Events"].ttl_attr == "ttl_retention"
    assert PERSON_B_TABLES["Idempotency_Records"].ttl_attr == "expiration"
    assert PERSON_B_TABLES["Idempotency_Records"].pk_attr == "id"
    assert PERSON_B_TABLES["Idempotency_Records"].sk_attr == "sort_key"


# ----------------------------------------------------------------------
# Group 2: LocalSQLiteClient (CRUD, if_not_exists, Optimistic Lock, TTL, SQL)
# ----------------------------------------------------------------------
def test_sqlite_crud_optimistic_lock_and_ttl(isolated_env):
    db, _ = isolated_env

    # CRUD & if_not_exists
    wallet = {
        "pk": "COMP#COMP-TEST",
        "sk": "WALLET",
        "balance": 1_000_000,
        "version": 1,
    }
    db.put_item("Customer_Wallets", wallet, if_not_exists=True)
    assert db.get_item("Customer_Wallets", "COMP#COMP-TEST", "WALLET")["balance"] == 1_000_000

    with pytest.raises(OptimisticLockConflictError):
        db.put_item("Customer_Wallets", wallet, if_not_exists=True)

    # Optimistic Locking: correct version succeeds & increments to 2
    updated = db.update_item_with_version(
        "Customer_Wallets",
        "COMP#COMP-TEST",
        "WALLET",
        {"balance": 700_000},
        expected_version=1,
    )
    assert updated["balance"] == 700_000
    assert updated["version"] == 2

    # Optimistic Locking: stale version=1 raises 409 OptimisticLockConflictError
    with pytest.raises(OptimisticLockConflictError):
        db.update_item_with_version(
            "Customer_Wallets",
            "COMP#COMP-TEST",
            "WALLET",
            {"balance": 500_000},
            expected_version=1,
        )

    # Query prefix & scan filters
    db.put_item(
        "Chat_Messages",
        {"pk": "CONV#C1#S1", "sk": "MSG#01", "sender_id": "BUYER", "message_text": "hi"},
    )
    db.put_item(
        "Chat_Messages",
        {"pk": "CONV#C1#S1", "sk": "MSG#02", "sender_id": "SHOP", "message_text": "hello"},
    )
    msgs = db.query("Chat_Messages", "CONV#C1#S1", sk_prefix="MSG#")
    assert len(msgs) == 2
    shop_only = db.scan("Chat_Messages", filters={"sender_id": "SHOP"})
    assert len(shop_only) == 1

    # TTL filtering: expired items are invisible and can be overwritten
    now = int(time.time())
    db.put_item(
        "Customer_Behavior_Events",
        {
            "pk": "COMP#COMP-001",
            "sk": "EVT#EXPIRED",
            "event_type": "VIEW",
            "ttl_retention": now - 10,
        },
    )
    db.put_item(
        "Customer_Behavior_Events",
        {
            "pk": "COMP#COMP-001",
            "sk": "EVT#ACTIVE",
            "event_type": "VIEW",
            "ttl_retention": now + 3600,
        },
    )
    assert db.get_item("Customer_Behavior_Events", "COMP#COMP-001", "EVT#EXPIRED") is None
    assert db.get_item("Customer_Behavior_Events", "COMP#COMP-001", "EVT#ACTIVE") is not None
    assert len(db.query("Customer_Behavior_Events", "COMP#COMP-001")) == 1

    # Delete
    db.delete_item("Customer_Behavior_Events", "COMP#COMP-001", "EVT#ACTIVE")
    assert db.get_item("Customer_Behavior_Events", "COMP#COMP-001", "EVT#ACTIVE") is None

    # Read-only SQL blocks mutations
    with pytest.raises(ValidationError):
        db.execute_readonly_sql("DROP TABLE parquet_orders")
    with pytest.raises(ValidationError):
        db.execute_readonly_sql("DELETE FROM parquet_orders")


# ----------------------------------------------------------------------
# Group 3: Idempotency Guard (3 calls -> executes exactly once)
# ----------------------------------------------------------------------
def test_run_idempotent_executes_once(isolated_env):
    db, _ = isolated_env
    calls = {"count": 0}

    def debit_once():
        calls["count"] += 1
        return {"txnId": "WTXN-001", "amount": 500_000}

    r1 = run_idempotent("KEY-ORDER-001", debit_once, ttl_seconds=3600, db=db)
    r2 = run_idempotent("KEY-ORDER-001", debit_once, ttl_seconds=3600, db=db)
    r3 = run_idempotent("KEY-ORDER-001", debit_once, ttl_seconds=3600, db=db)

    assert calls["count"] == 1
    assert r1 == r2 == r3 == {"txnId": "WTXN-001", "amount": 500_000}


# ----------------------------------------------------------------------
# Group 4: CacheClient & 20 Concurrent Threads Racing for 5 Quota Slots
# ----------------------------------------------------------------------
def test_cache_and_atomic_flash_sale_concurrency(isolated_env):
    _, cache = isolated_env

    # Cache JSON get/set/delete_prefix
    cache.set_json("catalog:products:all", [{"sku": "A4-DD70"}], ttl_seconds=60)
    cache.set_json("catalog:products:SHOP-ANPHAT", [{"sku": "A4-DD70"}], ttl_seconds=60)
    assert cache.get_json("catalog:products:all") == [{"sku": "A4-DD70"}]
    removed = cache.delete_prefix("catalog:products:")
    assert removed == 2
    assert cache.get_json("catalog:products:all") is None

    # 20 concurrent threads racing for 5 Flash Sale slots
    quota_key = "flash:TEST-CONCURRENCY:SKU1"
    cache.set_quota(quota_key, 5, ttl_seconds=300)

    def try_claim(_idx: int):
        return cache.atomic_claim_quota(quota_key, qty=1)

    with ThreadPoolExecutor(max_workers=20) as pool:
        outcomes = list(pool.map(try_claim, range(20)))

    succeeded = [o for o in outcomes if o[0] is True]
    failed = [o for o in outcomes if o[0] is False]

    assert len(succeeded) == 5
    assert len(failed) == 15
    assert cache.get_quota(quota_key) == 0


# ----------------------------------------------------------------------
# Group 5: Idempotent Seed Data Verification (07-seed-data.md)
# ----------------------------------------------------------------------
def test_seed_all_is_idempotent_and_matches_spec(isolated_env):
    db, cache = isolated_env

    seed_all(reset=True, db=db, cache=cache)
    seed_all(reset=False, db=db, cache=cache)  # Second run must not duplicate

    assert db.count_items("Platform_Vouchers") == 2
    assert db.count_items("Shop_Vouchers") == 3
    assert db.count_items("Customer_Wallets") == 3
    assert db.count_items("Flash_Sale_Campaigns") == 2
    assert db.count_items("B2B_Tenders") == 1
    assert db.count_items("Tender_Bids") == 1
    assert db.count_items("Chat_Messages") == 2
    assert db.count_items("Support_Tickets") == 3  # 2 reviews + 1 ticket
    assert db.count_items("Products_Catalog") == 10
    assert db.count_items("Shops") == 4

    # Verify key seed figures
    w1 = db.get_item("Customer_Wallets", "COMP#COMP-001", "WALLET")
    assert w1["balance"] == 5_000_000
    assert w1["membership_tier"] == "GOLD"

    # Flash sale quota warmed in cache
    assert cache.get_quota("flash:FLASH-GOLD-01:INK-CAN325") == 10

    # Local Athena SQL table populated with 3 shops
    sql_rows = db.execute_readonly_sql(
        "SELECT shop_id, COUNT(order_id) AS total_orders, SUM(total_amount) AS revenue "
        "FROM parquet_orders GROUP BY shop_id ORDER BY shop_id"
    )
    assert len(sql_rows) == 3
    assert {r["shop_id"] for r in sql_rows} == {"SHOP-ANPHAT", "SHOP-MINHLONG", "SHOP-HOANGGIA"}


# ----------------------------------------------------------------------
# Group 6: Local Runner, RBAC Demo Role Switcher, KYB Guard & A<->B Contracts
# ----------------------------------------------------------------------
def test_local_runner_rbac_kyb_and_contracts(isolated_env):
    db, cache = isolated_env
    seed_all(reset=True, db=db, cache=cache)

    app = create_app()
    with TestClient(app) as client:
        # /health
        r_health = client.get("/health")
        assert r_health.status_code == 200
        body = r_health.json()
        assert body["status"] == "ok"
        assert body["dbMode"] == "local_sqlite"
        assert body["faultInject"] == "NONE"

        # /api/v1/meta/demo-users with Role Switcher header
        r_users = client.get("/api/v1/meta/demo-users", headers={"X-Demo-User": "u-platform"})
        assert r_users.status_code == 200
        data = r_users.json()
        assert data["activeUser"]["user_id"] == "u-platform"
        assert data["activeUser"]["role"] == Role.PLATFORM_ADMIN.value
        assert len(data["users"]) == len(DEMO_USERS) == 10

        # /api/v1/meta/tables
        r_tables = client.get("/api/v1/meta/tables")
        assert r_tables.status_code == 200
        assert r_tables.json()["personBTableCount"] == 11

    # KYB guard blocks COMP-003 (u-tp-admin) with 403 COMPANY_NOT_VERIFIED
    unverified_user = resolve_user_from_headers(x_demo_user="u-tp-admin")
    assert unverified_user.kyb_status == "PENDING_KYB"
    with pytest.raises(CompanyNotVerifiedError) as exc_info:
        require_verified_kyb(unverified_user)
    assert exc_info.value.status_code == 403
    assert exc_info.value.error_code == "COMPANY_NOT_VERIFIED"

    # Contract C1 (Voucher stub)
    v_res = apply_vouchers_contract(
        VoucherApplyRequest(
            company_id="COMP-001",
            items=[
                CartLineItemDTO(
                    shop_id="SHOP-ANPHAT",
                    sku_code="A4-DD70",
                    qty=10,
                    unit_price=313_500,
                    line_subtotal=3_135_000,
                )
            ],
        )
    )
    assert v_res.final_payable_amount == 3_135_000

    # Contract C2 (Wallet stub)
    d_res = debit_wallet_contract(
        WalletDebitRequest(company_id="COMP-001", order_id="O-1", amount=100_000, idempotency_key="K1")
    )
    assert d_res.amount == 100_000
    rf_res = refund_wallet_contract(
        WalletRefundRequest(company_id="COMP-001", order_id="O-1", amount=100_000, idempotency_key="K2")
    )
    assert rf_res.amount == 100_000

    # Contract C3 (EventBridge local dispatch)
    received = []
    register_local_event_handler("officehub.order.confirmed", lambda dt, p: received.append((dt, p)))
    evt = OrderConfirmedEvent(
        order_id="O-20261201-0001",
        company_id="COMP-001",
        shop_ids=["SHOP-ANPHAT"],
        total_amount=5_000_000,
    )
    pub = publish_event("officehub.order.confirmed", evt.model_dump())
    assert pub["handlersInvoked"] >= 1
    assert len(received) == 1
    assert received[0][1]["order_id"] == "O-20261201-0001"

    # Contract C4 (Tender->Order stub + shared FAULT_INJECT flag)
    award_res = create_order_from_tender_contract(
        TenderAwardOrderRequest(
            tender_id="TND-2026-001",
            company_id="COMP-001",
            shop_id="SHOP-HOANGGIA",
            title="300 ghế Ergo",
            target_qty=300,
            bid_unit_price=2_400_000,
            total_bid_amount=720_000_000,
        )
    )
    assert award_res.order_status == "CONFIRMED_FROM_TENDER"
    assert db.get_item("B2B_Orders", f"ORDER#{award_res.order_id}", "META") is not None

    set_fault_injection("PAYMENT_FAIL", updated_by="u-platform")
    assert get_fault_injection() == "PAYMENT_FAIL"
    set_fault_injection("NONE", updated_by="u-platform")
    assert get_fault_injection() == "NONE"


# ----------------------------------------------------------------------
# Group 7: Review Hardening Tests (SQLite prefix escape, Idempotency retry/TTL,
#          Live KYB sync, RBAC 403, AppError JSON 401, Contract ValidationError)
# ----------------------------------------------------------------------
def test_sqlite_query_escapes_underscore_in_sk_prefix(isolated_env):
    db, _ = isolated_env
    db.put_item("Chat_Messages", {"pk": "CONV#A#B", "sk": "MSG_01", "message_text": "exact"})
    db.put_item("Chat_Messages", {"pk": "CONV#A#B", "sk": "MSGX01", "message_text": "wildcard-trap"})

    matched = db.query("Chat_Messages", "CONV#A#B", sk_prefix="MSG_")
    assert len(matched) == 1
    assert matched[0]["sk"] == "MSG_01"


def test_run_idempotent_cleanup_on_error_and_ttl_expiry(isolated_env):
    db, _ = isolated_env
    attempts = {"count": 0}

    def flaky_once():
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("transient network failure")
        return {"ok": True, "attempt": attempts["count"]}

    with pytest.raises(RuntimeError):
        run_idempotent("KEY-RETRY", flaky_once, ttl_seconds=60, db=db)

    # Lock was cleaned up on exception, so retry succeeds
    res = run_idempotent("KEY-RETRY", flaky_once, ttl_seconds=60, db=db)
    assert res == {"ok": True, "attempt": 2}

    # Expired completed record allows fresh execution
    db.put_item(
        "Idempotency_Records",
        {
            "id": "KEY-EXPIRED",
            "sort_key": "IDEMPOTENCY",
            "status": "COMPLETED",
            "result": {"stale": True},
            "expiration": int(time.time()) - 5,
        },
    )
    fresh = run_idempotent("KEY-EXPIRED", lambda: {"stale": False}, ttl_seconds=60, db=db)
    assert fresh == {"stale": False}


def test_live_kyb_sync_rbac_and_error_handlers(isolated_env):
    db, cache = isolated_env
    seed_all(reset=True, db=db, cache=cache)

    # Initially u-tp-admin (COMP-003) is PENDING_KYB -> blocked
    user_before = resolve_user_from_headers(x_demo_user="u-tp-admin")
    assert user_before.kyb_status == "PENDING_KYB"
    with pytest.raises(CompanyNotVerifiedError):
        require_verified_kyb(user_before)

    # Admin updates COMP-003 in B2B_Companies to VERIFIED -> authz immediately reflects live DB state
    db.update_item_with_version(
        "B2B_Companies",
        "COMP#COMP-003",
        "PROFILE",
        {"kyb_status": "VERIFIED"},
        expected_version=1,
    )
    user_after = resolve_user_from_headers(x_demo_user="u-tp-admin")
    assert user_after.kyb_status == "VERIFIED"
    require_verified_kyb(user_after)  # Must not raise

    # require_roles blocks unauthorized role with 403 FORBIDDEN
    admin_guard = require_roles(Role.PLATFORM_ADMIN)
    with pytest.raises(ForbiddenError) as exc_forb:
        admin_guard(user=user_after)
    assert exc_forb.value.status_code == 403
    assert exc_forb.value.error_code == "FORBIDDEN"

    # Global AppError handler on local_runner returns structured 401 JSON for unknown demo user
    app = create_app()
    with TestClient(app) as client:
        r_bad = client.get("/api/v1/meta/demo-users", headers={"X-Demo-User": "u-does-not-exist"})
        assert r_bad.status_code == 401
        assert r_bad.json()["errorCode"] == "UNAUTHORIZED"

    # Contracts: invalid fault mode raises ValidationError (422) and tender order stores warranty/delivery
    with pytest.raises(ValidationError) as exc_val:
        set_fault_injection("INVALID_MODE")  # type: ignore[arg-type]
    assert exc_val.value.status_code == 422

    order_res = create_order_from_tender_contract(
        TenderAwardOrderRequest(
            tender_id="TND-2026-001",
            company_id="COMP-001",
            shop_id="SHOP-HOANGGIA",
            title="300 ghế Ergo",
            target_qty=300,
            bid_unit_price=2_400_000,
            total_bid_amount=720_000_000,
            warranty_months=36,
            delivery_days=10,
        )
    )
    stored_order = db.get_item("B2B_Orders", f"ORDER#{order_res.order_id}", "META")
    assert stored_order["warranty_months"] == 36
    assert stored_order["delivery_days"] == 10
