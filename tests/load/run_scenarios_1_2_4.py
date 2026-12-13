"""
Live HTTP Verification Runner for Person A's Scenarios 1, 2, and 4.
Spins up a real Uvicorn HTTP server for `backend.local_runner:app` on port 8011,
sends real HTTP requests via `requests` + 20 concurrent threads, and asserts every invariant.

Run with:
    python tests/load/run_scenarios_1_2_4.py
"""

from __future__ import annotations

import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import requests
import uvicorn

from backend.local_runner import app

PORT = 8011
BASE_URL = f"http://127.0.0.1:{PORT}/api/v1"


def start_server() -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(50):
        try:
            r = requests.get(f"{BASE_URL}/health", timeout=0.5)
            if r.status_code == 200:
                return server
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("Local Runner failed to start on port 8011")


def run_scenario_1() -> None:
    print("\n=== SCENARIO 1: Happy Path 3 Shops + VietQR + Bell + Invoice + 5% Settlement ===")
    requests.post(f"{BASE_URL}/admin/demo/reset").raise_for_status()

    checkout = requests.post(
        f"{BASE_URL}/orders/checkout",
        json={
            "companyId": "COMP-002",
            "userId": "u-bm-req",
            "items": [
                {"skuCode": "A4-DD70", "qty": 60},
                {"skuCode": "TONER-HP78A", "qty": 2},
                {"skuCode": "CHAIR-ERGO", "qty": 3},
            ],
            "paymentMethod": "VIETQR",
            "shippingAddress": "45 Nguyễn Hữu Cảnh, TP.HCM",
            "bypassPrCheck": True,
        },
        headers={"Idempotency-Key": "HTTP-SCENARIO-1"},
    ).json()
    assert checkout["ok"] and checkout["orderStatus"] == "AWAITING_PAYMENT"
    order_id = checkout["orderId"]
    assert checkout["grandTotal"] == 31486400

    confirm = requests.post(
        f"{BASE_URL}/orders/{order_id}/confirm-transfer",
        json={"gatewayRef": "VCB-LIVE-001"},
    ).json()
    assert confirm["ok"] and confirm["orderStatus"] == "CONFIRMED"
    assert len(confirm["shipmentIds"]) == 3 and confirm["notificationsSent"] == 3

    # Verify Shop An Phat bell + deliver + invoice + 5% settlement
    bell = requests.get(f"{BASE_URL}/shops/SHOP-ANPHAT/notifications").json()
    assert bell["unreadCount"] == 1
    ship_id = requests.get(f"{BASE_URL}/shops/SHOP-ANPHAT/shipments").json()["shipments"][0]["shipment_id"]
    delivered = requests.post(f"{BASE_URL}/shops/SHOP-ANPHAT/shipments/{ship_id}/deliver").json()
    assert delivered["invoice"]["invoiceNumber"].startswith("HD-ANPHAT-")
    assert delivered["settlement"]["commission_fee"] == 871200
    assert delivered["settlement"]["net_payout"] == 18295200
    print(f"PASS: Order {order_id} CONFIRMED, 3 shipments, 3 bells, invoice {delivered['invoice']['invoiceNumber']}.")


def run_scenario_2() -> None:
    print("\n=== SCENARIO 2: Fault Injection Rollback (T3 -> C2 -> C1 & T4 -> C3 -> C2 -> C1) ===")
    requests.post(f"{BASE_URL}/admin/demo/reset").raise_for_status()
    requests.post(
        f"{BASE_URL}/admin/demo/fault-injection",
        json={"faultType": "PAYMENT_FAIL", "enabled": True},
    ).raise_for_status()

    r1 = requests.post(
        f"{BASE_URL}/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "A4-DD70", "qty": 60}, {"skuCode": "TONER-HP78A", "qty": 2}],
            "paymentMethod": "NET30",
        },
        headers={"Idempotency-Key": "HTTP-SCENARIO-2A"},
    ).json()
    assert not r1["ok"] and r1["orderStatus"] == "CANCELLED_COMPENSATED"
    assert r1["compensatedSteps"] == ["C2", "C1"]
    assert requests.get(f"{BASE_URL}/products/A4-DD70").json()["availableQty"] == 500
    assert requests.get(f"{BASE_URL}/products/TONER-HP78A").json()["availableQty"] == 5

    # Switch to SHIPPING_FAIL
    requests.post(
        f"{BASE_URL}/admin/demo/fault-injection",
        json={"faultType": "PAYMENT_FAIL", "enabled": False},
    ).raise_for_status()
    requests.post(
        f"{BASE_URL}/admin/demo/fault-injection",
        json={"faultType": "SHIPPING_FAIL", "enabled": True},
    ).raise_for_status()

    r2 = requests.post(
        f"{BASE_URL}/orders/checkout",
        json={
            "companyId": "COMP-001",
            "userId": "u-sv-appr",
            "items": [{"skuCode": "TONER-HP78A", "qty": 2}],
            "paymentMethod": "NET30",
        },
        headers={"Idempotency-Key": "HTTP-SCENARIO-2B"},
    ).json()
    assert not r2["ok"] and r2["orderStatus"] == "CANCELLED_COMPENSATED"
    assert r2["compensatedSteps"] == ["C3", "C2", "C1"]
    assert requests.get(f"{BASE_URL}/products/TONER-HP78A").json()["availableQty"] == 5
    print("PASS: Both PAYMENT_FAIL (C2->C1) and SHIPPING_FAIL (C3->C2->C1) rolled back cleanly.")


def run_scenario_4() -> None:
    print("\n=== SCENARIO 4: 20 Concurrent HTTP Requests vs 5 TONER-HP78A ===")
    requests.post(f"{BASE_URL}/admin/demo/reset").raise_for_status()
    initial = requests.get(f"{BASE_URL}/products/TONER-HP78A").json()["availableQty"]
    assert initial == 5

    def _hit(idx: int) -> dict:
        resp = requests.post(
            f"{BASE_URL}/orders/checkout",
            json={
                "companyId": "COMP-001",
                "userId": "u-sv-appr",
                "items": [{"skuCode": "TONER-HP78A", "qty": 2}],
                "paymentMethod": "NET30",
            },
            headers={"Idempotency-Key": f"HTTP-CONC-{idx}"},
            timeout=10,
        )
        return resp.json()

    t0 = time.perf_counter()
    results = []
    with ThreadPoolExecutor(max_workers=20) as pool:
        futs = [pool.submit(_hit, i) for i in range(20)]
        for f in as_completed(futs):
            results.append(f.result())
    elapsed = (time.perf_counter() - t0) * 1000

    ok_count = sum(1 for r in results if r.get("ok") and r.get("orderStatus") == "CONFIRMED")
    fail_count = len(results) - ok_count
    final_prod = requests.get(f"{BASE_URL}/products/TONER-HP78A").json()

    assert ok_count == 2, f"Expected 2 confirmed orders, got {ok_count}"
    assert fail_count == 18
    assert final_prod["availableQty"] == 1
    assert final_prod["lockedQty"] == 0
    print(
        f"PASS: 20 concurrent HTTP requests finished in {elapsed:.0f}ms -> "
        f"{ok_count} CONFIRMED, {fail_count} rejected, final stock = {final_prod['availableQty']} (NEVER negative)."
    )


if __name__ == "__main__":
    srv = start_server()
    try:
        run_scenario_1()
        run_scenario_2()
        run_scenario_4()
        print("\nALL LIVE HTTP SCENARIOS (1, 2, 4) PASSED 100%!")
    finally:
        srv.should_exit = True
