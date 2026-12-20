import React, { useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Copy,
  CreditCard,
  QrCode,
  Send,
  ShieldAlert,
  Wallet,
} from 'lucide-react'
import SagaTracePanel from '../../components/core/SagaTracePanel'
import { api, formatVND } from '../../services/api'
import { useAppStore } from '../../stores/useAppStore'

export default function CheckoutPage() {
  const {
    cartItems,
    cartPricing,
    currentUser,
    activeOrderId,
    clearCart,
    setPage,
  } = useAppStore()

  const [paymentMethod, setPaymentMethod] = useState('VIETQR')
  const [shippingAddress, setShippingAddress] = useState(
    'Số 45 Nguyễn Hữu Cảnh, Bình Thạnh, TP.HCM'
  )
  const [note, setNote] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const [needsPR, setNeedsPR] = useState(false)
  const [prCreated, setPrCreated] = useState(null)

  // Active order & VietQR state (loaded from real API)
  const [sagaResult, setSagaResult] = useState(null)
  const [vietqr, setVietqr] = useState(null)
  const [trace, setTrace] = useState([])
  const [orderStatus, setOrderStatus] = useState('')
  const [copiedField, setCopiedField] = useState('')
  const [orders, setOrders] = useState([])

  const loadRecentOrders = async () => {
    try {
      const data = await api.listOrders(currentUser?.companyId)
      setOrders(data.orders || [])
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadRecentOrders()
  }, [currentUser?.companyId])

  useEffect(() => {
    if (activeOrderId) {
      inspectOrder(activeOrderId)
    }
  }, [activeOrderId])

  const inspectOrder = async (orderId) => {
    try {
      const detail = await api.getOrderDetail(orderId)
      setOrderStatus(detail.order.order_status)
      setTrace(detail.sagaTrace || [])
      setSagaResult({ orderId, orderStatus: detail.order.order_status, ok: true })
      if (detail.order.payment_method === 'VIETQR') {
        const qr = await api.getOrderVietQR(orderId)
        setVietqr(qr)
      } else {
        setVietqr(null)
      }
    } catch (err) {
      setErrorMsg(err.message)
    }
  }

  const handleCheckout = async () => {
    if (!cartItems.length || !currentUser) return
    setSubmitting(true)
    setErrorMsg('')
    setNeedsPR(false)
    setPrCreated(null)

    const idempotencyKey = `WEB-${currentUser.companyId}-${Date.now()}`
    try {
      const res = await api.checkout(
        {
          companyId: currentUser.companyId,
          userId: currentUser.userId,
          items: cartItems,
          paymentMethod,
          shippingAddress,
        },
        idempotencyKey
      )
      setSagaResult(res)
      setOrderStatus(res.orderStatus)
      setTrace(res.trace || [])
      if (res.vietqr) {
        setVietqr(res.vietqr)
      } else {
        setVietqr(null)
      }
      if (res.ok) {
        clearCart()
      }
      await loadRecentOrders()
    } catch (err) {
      if (err.status === 409 && err.data?.detail?.code === 'REQUIRES_PR_APPROVAL') {
        setNeedsPR(true)
        setErrorMsg(err.data.detail.message)
      } else {
        setErrorMsg(err.message)
      }
    } finally {
      setSubmitting(false)
    }
  }

  const handleSendPR = async () => {
    if (!cartItems.length || !currentUser) return
    setSubmitting(true)
    setErrorMsg('')
    try {
      const res = await api.createPR({
        companyId: currentUser.companyId,
        requesterUserId: currentUser.userId,
        items: cartItems,
        paymentMethod,
        shippingAddress,
        note: note || 'Đề xuất mua sắm vật tư B2B',
      })
      setPrCreated(res.purchaseRequest)
      setNeedsPR(false)
      clearCart()
    } catch (err) {
      setErrorMsg(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  const handleConfirmTransfer = async () => {
    if (!sagaResult?.orderId) return
    setSubmitting(true)
    setErrorMsg('')
    try {
      const res = await api.confirmTransfer(sagaResult.orderId, `VCB-${Date.now()}`)
      setSagaResult(res)
      setOrderStatus(res.orderStatus)
      setTrace(res.trace || [])
      await loadRecentOrders()
    } catch (err) {
      setErrorMsg(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  const copyText = (label, value) => {
    navigator.clipboard?.writeText(String(value))
    setCopiedField(label)
    setTimeout(() => setCopiedField(''), 1500)
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold text-slate-900">
        Thanh Toán Đơn Hàng Doanh Nghiệp
      </h1>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Left: Checkout Form or Active VietQR Card */}
        <div className="space-y-4">
          {cartItems.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-base font-bold text-slate-900">Thông tin đặt hàng</h2>
              <div className="mt-3 space-y-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700">
                    Địa chỉ giao hàng doanh nghiệp
                  </label>
                  <input
                    type="text"
                    value={shippingAddress}
                    onChange={(e) => setShippingAddress(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700">
                    Phương thức thanh toán
                  </label>
                  <div className="mt-1.5 grid grid-cols-1 gap-2 sm:grid-cols-3">
                    <button
                      type="button"
                      onClick={() => setPaymentMethod('VIETQR')}
                      className={`flex items-center justify-center gap-2 rounded-xl border p-3 text-xs font-bold transition ${
                        paymentMethod === 'VIETQR'
                          ? 'border-[#EE4D2D] bg-orange-50 text-[#EE4D2D]'
                          : 'border-slate-200 text-slate-600 hover:border-slate-300'
                      }`}
                    >
                      <QrCode className="h-4 w-4" />
                      VietQR (VCB)
                    </button>
                    <button
                      type="button"
                      onClick={() => setPaymentMethod('WALLET')}
                      className={`flex items-center justify-center gap-2 rounded-xl border p-3 text-xs font-bold transition ${
                        paymentMethod === 'WALLET'
                          ? 'border-[#EE4D2D] bg-orange-50 text-[#EE4D2D]'
                          : 'border-slate-200 text-slate-600 hover:border-slate-300'
                      }`}
                    >
                      <Wallet className="h-4 w-4" />
                      Ví Doanh Nghiệp
                    </button>
                    <button
                      type="button"
                      onClick={() => setPaymentMethod('NET30')}
                      className={`flex items-center justify-center gap-2 rounded-xl border p-3 text-xs font-bold transition ${
                        paymentMethod === 'NET30'
                          ? 'border-[#EE4D2D] bg-orange-50 text-[#EE4D2D]'
                          : 'border-slate-200 text-slate-600 hover:border-slate-300'
                      }`}
                    >
                      <CreditCard className="h-4 w-4" />
                      Công nợ Net-30
                    </button>
                  </div>
                </div>

                {cartPricing && (
                  <div className="rounded-xl bg-slate-50 p-3 text-sm">
                    <div className="flex justify-between">
                      <span>Tổng thanh toán ({cartPricing.shopGroups.length} shop):</span>
                      <strong className="text-lg text-[#EE4D2D]">
                        {formatVND(cartPricing.grandTotal)}
                      </strong>
                    </div>
                  </div>
                )}

                {errorMsg && (
                  <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{errorMsg}</span>
                  </div>
                )}

                {needsPR ? (
                  <div className="space-y-2 rounded-xl border border-amber-200 bg-amber-50 p-3">
                    <input
                      type="text"
                      value={note}
                      onChange={(e) => setNote(e.target.value)}
                      placeholder="Ghi chú lý do đề xuất gửi APPROVER..."
                      className="w-full rounded-lg border border-amber-300 bg-white px-3 py-2 text-xs"
                    />
                    <button
                      onClick={handleSendPR}
                      disabled={submitting}
                      className="flex w-full items-center justify-center gap-2 rounded-xl bg-amber-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-amber-700"
                    >
                      <Send className="h-4 w-4" />
                      Gửi Yêu Cầu Phê Duyệt Nội Bộ (PR)
                    </button>
                  </div>
                ) : (
                  <button
                    onClick={handleCheckout}
                    disabled={submitting}
                    className="w-full rounded-xl bg-[#EE4D2D] px-4 py-3 text-sm font-bold text-white shadow hover:bg-orange-600 disabled:bg-slate-300"
                  >
                    {submitting ? 'Đang xử lý đơn hàng...' : 'Xác nhận Đặt hàng'}
                  </button>
                )}
              </div>
            </div>
          )}

          {prCreated && (
            <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-sm text-emerald-900">
              <div className="font-bold">Đã gửi Yêu cầu mua hàng {prCreated.pr_id}!</div>
              <p className="mt-1 text-xs">
                Hãy chuyển vai trò sang <strong>APPROVER</strong> ở góc trên phải rồi vào mục{' '}
                <button onClick={() => setPage('pr-inbox')} className="font-bold underline">
                  Duyệt PR
                </button>{' '}
                để kích hoạt Saga.
              </p>
            </div>
          )}

          {/* Dynamic VietQR Payment Box */}
          {vietqr && (
            <div className="rounded-2xl border-2 border-orange-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold text-slate-900">
                  Quét mã VietQR chuẩn Vietcombank
                </h2>
                <span className="rounded-full bg-orange-100 px-2.5 py-0.5 text-xs font-bold text-[#EE4D2D]">
                  {orderStatus}
                </span>
              </div>

              <div className="mt-4 flex flex-col items-center gap-4 sm:flex-row">
                <img
                  src={vietqr.vietqrUrl}
                  alt="VietQR Vietcombank"
                  className="h-52 w-52 rounded-xl border border-slate-200 bg-white object-contain p-1"
                />
                <div className="w-full flex-1 space-y-2 text-xs">
                  <div className="rounded-lg bg-slate-50 p-2.5">
                    <div className="text-slate-500">Ngân hàng</div>
                    <div className="font-bold text-slate-900">{vietqr.bankName}</div>
                  </div>
                  <div className="flex items-center justify-between rounded-lg bg-slate-50 p-2.5">
                    <div>
                      <div className="text-slate-500">Số tài khoản</div>
                      <div className="font-mono text-sm font-bold text-slate-900">
                        {vietqr.accountNo}
                      </div>
                    </div>
                    <button
                      onClick={() => copyText('stk', vietqr.accountNo)}
                      className="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] font-semibold hover:bg-slate-100"
                    >
                      <Copy className="mr-1 inline h-3 w-3" />
                      {copiedField === 'stk' ? 'Đã chép' : 'Copy'}
                    </button>
                  </div>
                  <div className="flex items-center justify-between rounded-lg bg-slate-50 p-2.5">
                    <div>
                      <div className="text-slate-500">Số tiền chính xác</div>
                      <div className="text-sm font-extrabold text-[#EE4D2D]">
                        {formatVND(vietqr.amount)}
                      </div>
                    </div>
                    <button
                      onClick={() => copyText('amount', vietqr.amount)}
                      className="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] font-semibold hover:bg-slate-100"
                    >
                      <Copy className="mr-1 inline h-3 w-3" />
                      {copiedField === 'amount' ? 'Đã chép' : 'Copy'}
                    </button>
                  </div>
                  <div className="flex items-center justify-between rounded-lg bg-amber-50 p-2.5">
                    <div>
                      <div className="text-amber-800">Nội dung chuyển khoản (Memo)</div>
                      <div className="font-mono text-sm font-bold text-amber-950">
                        {vietqr.memo}
                      </div>
                    </div>
                    <button
                      onClick={() => copyText('memo', vietqr.memo)}
                      className="rounded border border-amber-300 bg-white px-2 py-1 text-[11px] font-semibold hover:bg-amber-100"
                    >
                      <Copy className="mr-1 inline h-3 w-3" />
                      {copiedField === 'memo' ? 'Đã chép' : 'Copy'}
                    </button>
                  </div>
                </div>
              </div>

              {orderStatus === 'AWAITING_PAYMENT' && (
                <button
                  onClick={handleConfirmTransfer}
                  disabled={submitting}
                  className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-3 text-sm font-bold text-white hover:bg-emerald-700"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Tôi đã chuyển khoản (Xác nhận thanh toán)
                </button>
              )}
            </div>
          )}

          {sagaResult && !sagaResult.ok && (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
              <div className="flex items-center gap-2 font-bold">
                <ShieldAlert className="h-5 w-5" />
                Saga đã tự động Rollback ({sagaResult.orderStatus})
              </div>
              <p className="mt-1 text-xs">
                Lỗi: {sagaResult.error?.Error} — {sagaResult.error?.Cause}. Kho hàng và công nợ đã được hoàn nguyên an toàn.
              </p>
            </div>
          )}
        </div>

        {/* Right: Recent Orders & Collapsible Saga Inspector */}
        <div className="space-y-4">
          <details className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <summary className="cursor-pointer text-xs font-bold text-slate-700 hover:text-[#EE4D2D]">
              Xem tiến trình xử lý đơn hàng (Step Functions Saga)
            </summary>
            <div className="mt-3">
              <SagaTracePanel trace={trace} orderStatus={orderStatus} />
            </div>
          </details>

          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="text-sm font-bold text-slate-900">
              Đơn hàng gần đây ({orders.length})
            </h3>
            {orders.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">Chưa có đơn hàng nào.</p>
            ) : (
              <div className="mt-3 divide-y divide-slate-100">
                {orders.map((o) => (
                  <button
                    key={o.order_id}
                    onClick={() => inspectOrder(o.order_id)}
                    className="flex w-full items-center justify-between py-2.5 text-left text-xs hover:bg-slate-50"
                  >
                    <div>
                      <div className="font-mono font-bold text-slate-900">{o.order_id}</div>
                      <div className="text-slate-500">
                        {o.payment_method} · {(o.shop_ids || []).length} shop
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="font-bold text-[#EE4D2D]">{formatVND(o.grand_total)}</div>
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold">
                        {o.order_status}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
