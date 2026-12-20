/**
 * Real REST API Client connecting directly to OfficeHub B2B Backend (FastAPI / AWS API Gateway).
 * Zero fake/hardcoded data — every call hits live endpoints.
 */

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000/api/v1'

async function request(path, options = {}) {
  const { headers: customHeaders, ...restOptions } = options
  const token =
    typeof sessionStorage !== 'undefined'
      ? sessionStorage.getItem('officehub_access_token')
      : null
  const res = await fetch(`${API_BASE}${path}`, {
    ...restOptions,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(customHeaders || {}),
    },
  })

  const text = await res.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = { message: text }
  }

  if (!res.ok) {
    let msg = `HTTP ${res.status}`
    if (data) {
      if (typeof data.detail === 'string') {
        msg = data.detail
      } else if (Array.isArray(data.detail)) {
        msg = data.detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
      } else if (data.detail && typeof data.detail === 'object') {
        msg = data.detail.message || JSON.stringify(data.detail)
      } else {
        msg = data.message || data.error || msg
      }
    }
    const err = new Error(msg)
    err.status = res.status
    err.data = data
    throw err
  }
  return data
}

export const api = {
  // System & Demo controls
  getHealth: () => request('/health'),
  resetDemo: () => request('/admin/demo/reset', { method: 'POST' }),
  getFaultInjection: () => request('/admin/demo/fault-injection'),
  setFaultInjection: (faultType, enabled) =>
    request('/admin/demo/fault-injection', {
      method: 'POST',
      body: JSON.stringify({ faultType, enabled }),
    }),

  // Users (Role Switcher)
  getUsers: (companyId) =>
    request(`/users${companyId ? `?companyId=${encodeURIComponent(companyId)}` : ''}`),

  // Catalog & Storefront
  getShops: () => request('/shops'),
  getShopDetail: (shopId, companyId) =>
    request(`/shops/${encodeURIComponent(shopId)}${companyId ? `?companyId=${encodeURIComponent(companyId)}` : ''}`),
  getProducts: (params = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
    })
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request(`/products${suffix}`)
  },
  getProductDetail: (skuCode, companyId, qty) => {
    const qs = new URLSearchParams()
    if (companyId) qs.set('companyId', companyId)
    if (qty) qs.set('qty', String(qty))
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request(`/products/${encodeURIComponent(skuCode)}${suffix}`)
  },

  // Multi-shop Cart Pricing
  priceCart: (payload) =>
    request('/carts/price', { method: 'POST', body: JSON.stringify(payload) }),

  // Purchase Requests (PR Approval)
  createPR: (payload) =>
    request('/purchase-requests', { method: 'POST', body: JSON.stringify(payload) }),
  listPRs: (companyId, status) => {
    const qs = new URLSearchParams()
    if (companyId) qs.set('companyId', companyId)
    if (status) qs.set('status', status)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request(`/purchase-requests${suffix}`)
  },
  approvePR: (prId, approverUserId, comment = '') =>
    request(`/purchase-requests/${encodeURIComponent(prId)}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approverUserId, comment }),
    }),
  rejectPR: (prId, approverUserId, reason = '') =>
    request(`/purchase-requests/${encodeURIComponent(prId)}/reject`, {
      method: 'POST',
      body: JSON.stringify({ approverUserId, reason }),
    }),

  // Checkout Saga, VietQR & Trace
  checkout: (payload, idempotencyKey) =>
    request('/orders/checkout', {
      method: 'POST',
      headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {},
      body: JSON.stringify(payload),
    }),
  listOrders: (companyId) =>
    request(`/orders${companyId ? `?companyId=${encodeURIComponent(companyId)}` : ''}`),
  getOrderDetail: (orderId) => request(`/orders/${encodeURIComponent(orderId)}`),
  getOrderVietQR: (orderId) => request(`/orders/${encodeURIComponent(orderId)}/vietqr`),
  confirmTransfer: (orderId, gatewayRef) =>
    request(`/orders/${encodeURIComponent(orderId)}/confirm-transfer`, {
      method: 'POST',
      body: JSON.stringify({ gatewayRef }),
    }),
  getSagaTrace: (orderId) => request(`/sagas/${encodeURIComponent(orderId)}/trace`),

  // Seller Operations: Bell Notifications, Shipments, VAT Invoice & Settlements
  getShopNotifications: (shopId) =>
    request(`/shops/${encodeURIComponent(shopId)}/notifications`),
  markNotificationRead: (shopId, notifId) =>
    request(`/shops/${encodeURIComponent(shopId)}/notifications/${encodeURIComponent(notifId)}/read`, {
      method: 'PATCH',
    }),
  getShopShipments: (shopId) =>
    request(`/shops/${encodeURIComponent(shopId)}/shipments`),
  updateShipmentStatus: (shopId, shipId, status) =>
    request(`/shops/${encodeURIComponent(shopId)}/shipments/${encodeURIComponent(shipId)}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  deliverShipment: (shopId, shipId, receiverName = '') =>
    request(`/shops/${encodeURIComponent(shopId)}/shipments/${encodeURIComponent(shipId)}/deliver`, {
      method: 'POST',
      body: JSON.stringify({ receiverName }),
    }),
  getShopSettlements: (shopId) =>
    request(`/shops/${encodeURIComponent(shopId)}/settlements`),
}

export const formatVND = (n) =>
  new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' }).format(Number(n || 0))
