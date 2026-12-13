/**
 * k6 Load & Concurrency Test — Scenario 4 (Person A)
 * 20 concurrent VUs each ordering 2x TONER-HP78A when stock = 5.
 * Expected result:
 *   - Exactly 2 orders CONFIRMED
 *   - 18 orders rejected/cancelled (OutOfStockError / OptimisticLockConflict)
 *   - Final availableQty === 1 (NEVER negative)
 *
 * Run (with Local Runner active on http://localhost:8000):
 *   k6 run tests/load/test_concurrency.js
 */

import http from 'k6/http'
import { check } from 'k6'
import { Counter } from 'k6/metrics'

const BASE_URL = __ENV.API_BASE || 'http://localhost:8000/api/v1'

const confirmedOrders = new Counter('confirmed_orders')
const rejectedOrders = new Counter('rejected_orders')

export const options = {
  scenarios: {
    toner_contention: {
      executor: 'per-vu-iterations',
      vus: 20,
      iterations: 1,
      maxDuration: '30s',
    },
  },
  thresholds: {
    confirmed_orders: ['count==2'],
    rejected_orders: ['count==18'],
  },
}

export function setup() {
  // Reset database to clean seed state (TONER-HP78A available_qty = 5)
  const resetRes = http.post(`${BASE_URL}/admin/demo/reset`)
  check(resetRes, { 'reset succeeded': (r) => r.status === 200 })
  const prod = http.get(`${BASE_URL}/products/TONER-HP78A`).json()
  return { initialStock: prod.availableQty }
}

export default function () {
  const payload = JSON.stringify({
    companyId: 'COMP-001',
    userId: 'u-sv-appr',
    items: [{ skuCode: 'TONER-HP78A', qty: 2 }],
    paymentMethod: 'NET30',
    shippingAddress: 'Tầng 12, E-Town, Tân Bình, TP.HCM',
  })

  const res = http.post(`${BASE_URL}/orders/checkout`, payload, {
    headers: {
      'Content-Type': 'application/json',
      'Idempotency-Key': `K6-VU-${__VU}-${Date.now()}`,
    },
  })

  check(res, { 'status is 200': (r) => r.status === 200 })
  const body = res.json()
  if (body && body.ok && body.orderStatus === 'CONFIRMED') {
    confirmedOrders.add(1)
  } else {
    rejectedOrders.add(1)
  }
}

export function teardown(data) {
  const prod = http.get(`${BASE_URL}/products/TONER-HP78A`).json()
  console.log(
    `[Scenario 4] Initial stock: ${data.initialStock} -> Final stock: ${prod.availableQty} (locked: ${prod.lockedQty})`
  )
  if (prod.availableQty !== 1 || prod.lockedQty !== 0) {
    throw new Error(
      `INVENTORY INTEGRITY VIOLATION! Expected availableQty=1, lockedQty=0, got ${JSON.stringify(prod)}`
    )
  }
}
