import React, { useEffect, useState } from 'react'
import { AlertCircle, ArrowLeft, CheckCircle2, ShoppingCart } from 'lucide-react'
import { api, formatVND } from '../../services/api'
import { useAppStore } from '../../stores/useAppStore'

export default function ProductDetailPage() {
  const { selectedSkuCode, currentUser, setPage, addToCart } = useAppStore()
  const sku = selectedSkuCode || 'A4-DD70'
  const [product, setProduct] = useState(null)
  const [qty, setQty] = useState(1)
  const [loading, setLoading] = useState(true)
  const [moqWarning, setMoqWarning] = useState('')
  const [addedMsg, setAddedMsg] = useState('')

  useEffect(() => {
    setLoading(true)
    api
      .getProductDetail(sku, currentUser?.companyId)
      .then((d) => {
        setProduct(d)
        setQty(d.moq)
        setMoqWarning('')
      })
      .finally(() => setLoading(false))
  }, [sku, currentUser?.companyId])

  useEffect(() => {
    if (!product) return
    // Fetch live resolved price from backend whenever qty changes
    api
      .getProductDetail(sku, currentUser?.companyId, Math.max(1, qty))
      .then((d) => setProduct(d))
      .catch(() => {})

    if (qty < product.moq) {
      setMoqWarning(`Số lượng phải đạt tối thiểu MOQ = ${product.moq} ${product.unit}.`)
    } else if ((qty - product.moq) % product.orderIncrement !== 0) {
      const rem = (qty - product.moq) % product.orderIncrement
      const suggested = qty + (product.orderIncrement - rem)
      setMoqWarning(
        `Phải đặt theo bội số bước nhảy ${product.orderIncrement} tính từ MOQ ${product.moq} (gợi ý: ${suggested}).`
      )
    } else if (qty > product.availableQty) {
      setMoqWarning(`Vượt quá tồn kho khả dụng (${product.availableQty}).`)
    } else {
      setMoqWarning('')
    }
  }, [qty])

  if (loading || !product) {
    return <div className="py-12 text-center text-sm text-slate-500">Đang tải chi tiết SKU...</div>
  }

  const handleAdd = async () => {
    if (moqWarning) return
    await addToCart(product.skuCode, qty)
    setAddedMsg(`Đã thêm ${qty} ${product.unit} vào giỏ hàng đa shop!`)
  }

  return (
    <div className="space-y-5">
      <button
        onClick={() => setPage('catalog')}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-blue-700"
      >
        <ArrowLeft className="h-4 w-4" />
        Quay lại danh mục
      </button>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-2">
          <div className="flex items-center gap-2 text-xs">
            <span className="rounded bg-blue-50 px-2 py-0.5 font-semibold text-blue-700">
              {product.shopName}
            </span>
            <span className="font-mono text-slate-500">SKU: {product.skuCode}</span>
          </div>
          <h1 className="mt-2 text-2xl font-bold text-slate-900">{product.name}</h1>

          <div className="mt-4 flex flex-wrap items-baseline gap-3 rounded-xl bg-slate-50 p-4">
            <div className="text-3xl font-extrabold text-blue-700">
              {formatVND(product.resolvedPrice)}
            </div>
            <div className="text-sm text-slate-500">/ {product.unit} (chưa VAT 10%)</div>
            <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800">
              Nguồn giá: {product.priceSource}
            </span>
          </div>

          {/* Tiered Pricing Table */}
          <div className="mt-6">
            <h2 className="text-sm font-bold text-slate-900">Bảng giá chiết khấu bậc thang (B2B Volume Tiers)</h2>
            <div className="mt-2 overflow-hidden rounded-xl border border-slate-200">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5">Mức số lượng</th>
                    <th className="px-4 py-2.5">Chiết khấu</th>
                    <th className="px-4 py-2.5">Đơn giá</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  <tr>
                    <td className="px-4 py-2.5">Giá gốc (từ MOQ {product.moq})</td>
                    <td className="px-4 py-2.5">0%</td>
                    <td className="px-4 py-2.5 font-semibold">{formatVND(product.basePrice)}</td>
                  </tr>
                  {(product.tieredPrices || []).map((t, idx) => (
                    <tr key={idx} className="bg-emerald-50/40">
                      <td className="px-4 py-2.5 font-medium">
                        {t.max_qty ? `${t.min_qty} – ${t.max_qty}` : `≥ ${t.min_qty}`} {product.unit}
                      </td>
                      <td className="px-4 py-2.5 font-bold text-emerald-700">−{t.discount_pct}%</td>
                      <td className="px-4 py-2.5 font-bold text-blue-700">
                        {formatVND(t.unit_price)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* MOQ & Order Box */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">Đặt mua &amp; Kiểm tra MOQ</h2>
          <div className="mt-3 space-y-2 text-sm text-slate-600">
            <div className="flex justify-between">
              <span>MOQ tối thiểu:</span>
              <strong className="text-slate-900">{product.moq} {product.unit}</strong>
            </div>
            <div className="flex justify-between">
              <span>Bước nhảy (Increment):</span>
              <strong className="text-slate-900">+{product.orderIncrement}</strong>
            </div>
            <div className="flex justify-between">
              <span>Tồn kho khả dụng ({product.defaultWarehouse}):</span>
              <strong className="text-emerald-700">{product.availableQty}</strong>
            </div>
          </div>

          <div className="mt-4">
            <label className="block text-xs font-semibold text-slate-700">Số lượng đặt mua</label>
            <div className="mt-1 flex items-center gap-2">
              <button
                onClick={() => setQty((q) => Math.max(product.moq, q - product.orderIncrement))}
                className="rounded-lg border border-slate-300 px-3 py-2 font-bold hover:bg-slate-50"
              >
                −
              </button>
              <input
                type="number"
                value={qty}
                onChange={(e) => setQty(parseInt(e.target.value || '0', 10))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-center font-bold"
              />
              <button
                onClick={() => setQty((q) => q + product.orderIncrement)}
                className="rounded-lg border border-slate-300 px-3 py-2 font-bold hover:bg-slate-50"
              >
                +
              </button>
            </div>
          </div>

          {moqWarning ? (
            <div className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{moqWarning}</span>
            </div>
          ) : (
            <div className="mt-3 flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>Đạt chuẩn MOQ &amp; bước nhảy B2B.</span>
            </div>
          )}

          <div className="mt-4 border-t border-slate-100 pt-4 text-sm">
            <div className="flex justify-between">
              <span className="text-slate-600">Tạm tính (chưa VAT):</span>
              <strong>{formatVND(product.resolvedPrice * Math.max(0, qty))}</strong>
            </div>
            <div className="mt-1 flex justify-between text-base font-bold text-blue-700">
              <span>Gồm VAT 10%:</span>
              <span>{formatVND(Math.round(product.resolvedPrice * Math.max(0, qty) * 1.1))}</span>
            </div>
          </div>

          <button
            onClick={handleAdd}
            disabled={Boolean(moqWarning)}
            className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-bold text-white hover:bg-blue-700 disabled:bg-slate-300"
          >
            <ShoppingCart className="h-4 w-4" />
            Thêm vào giỏ hàng đa shop
          </button>

          {addedMsg && (
            <div className="mt-3 rounded-lg bg-blue-50 p-2.5 text-center text-xs font-semibold text-blue-800">
              {addedMsg}{' '}
              <button onClick={() => setPage('cart')} className="underline">
                Xem giỏ hàng →
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
