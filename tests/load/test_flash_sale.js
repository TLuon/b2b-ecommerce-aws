import http from "k6/http";
import { check, sleep } from "k6";
import { Counter } from "k6/metrics";

/**
 * TC-17: Flash Sale 100 VUs Concurrency Load Test (k6)
 *
 * Precondition:
 *   Seeded campaign FLASH-GOLD-01 has total_quota = 10, remaining_qty = 10.
 *   Run against local FastAPI (http://127.0.0.1:8000) or deployed API Gateway.
 *
 * Usage:
 *   k6 run tests/load/test_flash_sale.js
 *   k6 run -e BASE_URL=https://your-api.execute-api.ap-southeast-1.amazonaws.com tests/load/test_flash_sale.js
 */

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";
const CAMPAIGN_ID = __ENV.CAMPAIGN_ID || "FLASH-GOLD-01";
const SKU_CODE = __ENV.SKU_CODE || "INK-CAN325";

const claimedOk = new Counter("flash_sale_claimed_ok");
const soldOutRejected = new Counter("flash_sale_sold_out_422");
const serverErrors = new Counter("flash_sale_server_errors_5xx");

export const options = {
  scenarios: {
    flash_sale_burst: {
      executor: "per-vu-iterations",
      vus: 100,
      iterations: 1,
      maxDuration: "30s",
    },
  },
  thresholds: {
    flash_sale_claimed_ok: ["count==10"],
    flash_sale_sold_out_422: ["count==90"],
    flash_sale_server_errors_5xx: ["count==0"],
    http_req_duration: ["p(95)<2000"],
  },
};

export default function () {
  const url = `${BASE_URL}/api/v1/flash-sales/${CAMPAIGN_ID}/claim`;
  const payload = JSON.stringify({
    skuCode: SKU_CODE,
    qty: 1,
  });

  const params = {
    headers: {
      "Content-Type": "application/json",
      "X-Demo-User": "u-sv-req",
    },
  };

  const res = http.post(url, payload, params);

  if (res.status === 200) {
    claimedOk.add(1);
  } else if (res.status === 422) {
    soldOutRejected.add(1);
  } else if (res.status >= 500) {
    serverErrors.add(1);
  }

  check(res, {
    "status is 200 or 422": (r) => r.status === 200 || r.status === 422,
    "sold out has FLASH_SALE_SOLD_OUT": (r) => {
      if (r.status !== 422) return true;
      try {
        const body = r.json();
        return body.errorCode === "FLASH_SALE_SOLD_OUT";
      } catch (_err) {
        return false;
      }
    },
    "claimed response has non-negative remainingQty": (r) => {
      if (r.status !== 200) return true;
      try {
        const body = r.json();
        return body.claimed === true && body.remainingQty >= 0;
      } catch (_err) {
        return false;
      }
    },
  });

  sleep(0.05);
}
