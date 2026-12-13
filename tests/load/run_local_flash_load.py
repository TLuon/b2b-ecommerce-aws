"""TC-17: Local 100-concurrency Flash Sale load test harness (Python).

Verifies atomic quota enforcement on `POST /api/v1/flash-sales/FLASH-GOLD-01/claim`
when 100 concurrent buyers attempt to claim 1 unit each from a seeded quota of 10.
"""

from __future__ import annotations

import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all
from backend.local_runner import create_app


def run_flash_sale_load(total_requests: int = 100, expected_quota: int = 10) -> dict:
    """Execute `total_requests` concurrent claim calls and assert zero oversell."""
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    seed_all(reset=True, db=db, cache=cache)

    app = create_app()

    def _claim_once(_idx: int) -> tuple[int, str | None, int | None, float]:
        t0 = time.perf_counter()
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/flash-sales/FLASH-GOLD-01/claim",
                headers={"X-Demo-User": "u-sv-req"},
                json={"skuCode": "INK-CAN325", "qty": 1},
            )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        body = resp.json()
        return (
            resp.status_code,
            body.get("errorCode"),
            body.get("remainingQty"),
            elapsed_ms,
        )

    results: list[tuple[int, str | None, int | None, float]] = []
    with ThreadPoolExecutor(max_workers=total_requests) as pool:
        futures = [pool.submit(_claim_once, i) for i in range(total_requests)]
        for fut in as_completed(futures):
            results.append(fut.result())

    ok_results = [r for r in results if r[0] == 200]
    sold_out_results = [
        r for r in results if r[0] == 422 and r[1] == "FLASH_SALE_SOLD_OUT"
    ]
    err_5xx = [r for r in results if r[0] >= 500]
    other_results = [
        r
        for r in results
        if r[0] != 200 and not (r[0] == 422 and r[1] == "FLASH_SALE_SOLD_OUT")
    ]

    latencies = sorted(r[3] for r in results)
    p95_idx = min(len(latencies) - 1, int(len(latencies) * 0.95))
    summary = {
        "totalRequests": total_requests,
        "claimed200": len(ok_results),
        "soldOut422": len(sold_out_results),
        "serverErrors5xx": len(err_5xx),
        "otherResponses": len(other_results),
        "minRemainingQty": min((r[2] for r in ok_results if r[2] is not None), default=0),
        "latencyMinMs": round(latencies[0], 2),
        "latencyAvgMs": round(statistics.mean(latencies), 2),
        "latencyP95Ms": round(latencies[p95_idx], 2),
        "latencyMaxMs": round(latencies[-1], 2),
    }

    assert len(ok_results) == expected_quota, (
        f"Expected {expected_quota} 200 OK claims, got {len(ok_results)}"
    )
    assert len(sold_out_results) == total_requests - expected_quota, (
        f"Expected {total_requests - expected_quota} 422 FLASH_SALE_SOLD_OUT, "
        f"got {len(sold_out_results)}"
    )
    assert len(err_5xx) == 0, f"Unexpected 5xx responses: {err_5xx}"
    assert len(other_results) == 0, f"Unexpected status responses: {other_results}"
    assert summary["minRemainingQty"] >= 0, (
        f"Negative remainingQty detected: {summary['minRemainingQty']}"
    )
    return summary


if __name__ == "__main__":
    report = run_flash_sale_load()
    print("=== TC-17 Local Flash Sale Load Test (100 concurrent requests) ===")
    for key, val in report.items():
        print(f"  {key}: {val}")
    print("RESULT: PASS (0 oversell, 0 negative stock, 0 server errors)")
