import React, { useEffect } from 'react'
import { AlertTriangle, ArrowRight, ShoppingCart, Store, Trash2 } from 'lucide-react'
import { formatVND } from '../../services/api'
import { useAppStore } from '../../stores/useAppStore'

export default function CartPage() {
  const {
    cartItems,
    cartPricing,
    cartError,
    currentUser,
    refreshCartPricing,
    updateCartQty,
    removeFromCart,
    addToCart,
    clearCart,
    setPage,
  } = useAppStore()

  useEffect(() => {
    if (cartItems.length > 0 && !cartPricing) {
      refreshCartPricing()
    }
  }, [cartItems.length])

  const loadScenario1Cart = async () => {
    clearCart()
    await addToCart('A4-DD70', 60)
    await addToCart('TONER-HP78A', 2)
    await addToCart('CHAIR-ERGO', 3)
  }

  const exceedsAutoApprove =
    currentUser?.role === 'REQUESTER' &&
    currentUser?.autoApproveLimit !== null &&
    currentUser?.autoApproveLimit !== undefined &&
    cartPricing &&
    cartPricing.grandTotal > currentUser.autoApproveLimit

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Giỏ Hàng Đa Cửa Hàng (Multi-Shop Cart)</h1>
          <p className="text-sm text-slate-500">
            Tự động gom nhóm theo từng Shop, tính chiết khấu bậc thang &amp; VAT 10% qua API <code>POST /carts/price</code>.
          </p>
        </div>
        <button
          onClick={loadScenario1Cart}
          className="rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs font-bold text-blue-700 hover:bg-blue-100"
        >
          + Chọn nhanh giỏ Demo 3 Shop (60 A4 + 2 Mực + 3 Ghế)
        </button>
      </div>

      {cartError && (
        <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <strong>Lỗi kiểm tra giỏ hàng:</strong> {cartError}
          </div>
        </div>
      )}

      {cartItems.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <ShoppingCart className="mx-auto h-10 w-10 text-slate-300" />
          <p className="mt-2 text-sm text-slate-500">Giỏ hàng đang trống.</p>
          <button
            onClick={() => setPage('catalog')}
            className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Xem danh mục 3 Shop
          </button>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Grouped by Shop */}
          <div className="space-y-4 lg:col-span-2">
            {(cartPricing?.shopGroups || []).map((grp) => (
              <div
                key={grp.shopId}
                className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"
              >
                <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-4 py-3">
                  <div className="flex items-center gap-2 font-bold text-slate-800">
                    <Store className="h-4 w-4 text-blue-600" />
                    {grp.shopName}
                    <span className="font-mono text-xs font-normal text-slate-500">({grp.shopId})</span>
                  </div>
                  <div className="text-xs font-semibold text-slate-600">
                    Tổng shop (gồm VAT): <span className="text-blue-700">{formatVND(grp.total)}</span>
                  </div>
                </div>

                <div className="divide-y divide-slate-100">
                  {grp.items.map((item) => (
                    <div key={item.skuCode} className="flex flex-wrap items-center justify-between gap-4 p-4">
                      <div className="min-w-[200px] flex-1">
                        <div className="font-semibold text-slate-900">{item.productName}</div>
                        <div className="mt-0.5 text-xs text-slate-500">
                          SKU: {item.skuCode} · Đơn giá:{' '}
                          <strong className="text-blue-700">{formatVND(item.unitPrice)}</strong>{' '}
                          <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700">
                            {item.priceSource}
                          </span>
                        </div>
                      </div>

                      <div className="flex items-center gap-2">
                        <button
                          onClick={() =>
                            updateCartQty(
                              item.skuCode,
                              Math.max(item.moq, item.qty - item.orderIncrement)
                            )
                          }
                          className="rounded border border-slate-300 px-2.5 py-1 text-sm font-bold hover:bg-slate-50"
                        >
                          −
                        </button>
                        <span className="w-12 text-center text-sm font-bold">{item.qty}</span>
                        <button
                          onClick={() => updateCartQty(item.skuCode, item.qty + item.orderIncrement)}
                          className="rounded border border-slate-300 px-2.5 py-1 text-sm font-bold hover:bg-slate-50"
                        >
                          +
                        </button>
                      </div>

                      <div className="w-32 text-right">
                        <div className="text-sm font-bold text-slate-900">
                          {formatVND(item.lineSubtotal)}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          VAT: {formatVND(item.lineVat)}
                        </div>
                      </div>

                      <button
                        onClick={() => removeFromCart(item.skuCode)}
                        className="rounded p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                        title="Xóa khỏi giỏ"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>

          {/* Summary */}
          <div className="h-fit rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-bold text-slate-900">Tóm tắt đơn hàng</h2>
            {cartPricing && (
              <div className="mt-4 space-y-2.5 text-sm">
                <div className="flex justify-between text-slate-600">
                  <span>Số cửa hàng tham gia:</span>
                  <strong className="text-slate-900">{cartPricing.shopGroups.length} Shop</strong>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Tiền hàng (trước VAT):</span>
                  <strong className="text-slate-900">{formatVND(cartPricing.subtotal)}</strong>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Thuế GTGT (VAT 10%):</span>
                  <strong className="text-slate-900">{formatVND(cartPricing.vatAmount)}</strong>
                </div>
                <div className="flex justify-between border-t border-slate-200 pt-3 text-lg font-extrabold text-blue-700">
                  <span>Tổng thanh toán:</span>
                  <span>{formatVND(cartPricing.grandTotal)}</span>
                </div>
              </div>
            )}

            {exceedsAutoApprove && (
              <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <strong>Vượt hạn mức tự duyệt ({formatVND(currentUser.autoApproveLimit)})!</strong>{' '}
                Với vai trò <code>REQUESTER</code>, đơn này sẽ cần gửi <strong>Yêu cầu mua hàng (PR)</strong> cho <code>APPROVER</code> duyệt.
              </div>
            )}

            <button
              onClick={() => setPage('checkout')}
              disabled={!cartPricing}
              className="mt-5 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-bold text-white hover:bg-blue-700 disabled:bg-slate-300"
            >
              Tiến hành Thanh toán / Gửi PR
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
