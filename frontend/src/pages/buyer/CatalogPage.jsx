import React, { useEffect, useState } from 'react'
import { Package, Search, ShoppingBag, Store } from 'lucide-react'
import { api, formatVND } from '../../services/api'
import { useAppStore } from '../../stores/useAppStore'

const CATEGORIES = [
  { id: '', label: 'Tất cả ngành hàng' },
  { id: 'STATIONERY', label: 'Văn phòng phẩm' },
  { id: 'PRINTING', label: 'In ấn & Máy móc' },
  { id: 'FURNITURE_SAFETY', label: 'Nội thất & Bảo hộ' },
]

const PRICE_BADGE = {
  RFQ_QUOTE: { label: 'Bậc 1: Báo giá RFQ', cls: 'bg-purple-100 text-purple-800' },
  CONTRACT_PRICE: { label: 'Bậc 2: Hợp đồng khung', cls: 'bg-blue-100 text-blue-800' },
  TIERED_VOLUME: { label: 'Bậc 3: Chiết khấu bậc thang', cls: 'bg-emerald-100 text-emerald-800' },
  BASE_PRICE: { label: 'Bậc 4: Giá niêm yết', cls: 'bg-slate-100 text-slate-600' },
}

export default function CatalogPage() {
  const { currentUser, openProduct, openStorefront, addToCart } = useAppStore()
  const [products, setProducts] = useState([])
  const [shops, setShops] = useState([])
  const [search, setSearch] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [shopFilter, setShopFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [feedback, setFeedback] = useState('')

  const companyId = currentUser?.companyId || 'COMP-001'

  useEffect(() => {
    api.getShops().then((d) => setShops(d.shops || [])).catch(() => {})
  }, [])

  useEffect(() => {
    setLoading(true)
    api
      .getProducts({ companyId, search, categoryId, shopId: shopFilter })
      .then((d) => setProducts(d.products || []))
      .finally(() => setLoading(false))
  }, [companyId, search, categoryId, shopFilter])

  const handleQuickAdd = async (prod) => {
    await addToCart(prod.skuCode, prod.moq)
    setFeedback(`Đã thêm ${prod.moq} ${prod.unit} ${prod.name} vào giỏ hàng.`)
    setTimeout(() => setFeedback(''), 2500)
  }

  return (
    <div className="space-y-6">
      {/* Banner + 3 Shop quick cards */}
      <div className="rounded-2xl bg-gradient-to-r from-blue-700 to-indigo-700 p-6 text-white shadow">
        <h1 className="text-2xl font-bold">Sàn Mua Sắm Doanh Nghiệp OfficeHub B2B</h1>
        <p className="mt-1 text-sm text-blue-100">
          Gom đơn 3 nhà cung cấp chính hãng — Tự động áp giá 4 bậc, kiểm tra MOQ &amp; thanh toán 1 lần qua VietQR / Net-30.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {shops.map((s) => (
            <button
              key={s.shop_id}
              onClick={() => openStorefront(s.shop_id)}
              className="flex items-start gap-3 rounded-xl bg-white/10 p-3 text-left transition hover:bg-white/20"
            >
              <Store className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" />
              <div>
                <div className="text-sm font-bold">{s.name}</div>
                <div className="text-xs text-blue-100">{s.category} · MST {s.tax_code}</div>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Tìm theo tên sản phẩm hoặc mã SKU (VD: A4-DD70, TONER)..."
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-blue-500 focus:outline-none"
          />
        </div>

        <select
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          {CATEGORIES.map((c) => (
            <option key={c.id} value={c.id}>
              {c.label}
            </option>
          ))}
        </select>

        <select
          value={shopFilter}
          onChange={(e) => setShopFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">Tất cả 3 Shop</option>
          {shops.map((s) => (
            <option key={s.shop_id} value={s.shop_id}>
              {s.name}
            </option>
          ))}
        </select>
      </div>

      {feedback && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800">
          {feedback}
        </div>
      )}

      {/* Product Grid */}
      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Đang tải danh mục thật từ DynamoDB...</div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {products.map((p) => {
            const badge = PRICE_BADGE[p.priceSource] || PRICE_BADGE.BASE_PRICE
            return (
              <div
                key={p.skuCode}
                className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:shadow-md"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <button
                      onClick={() => openStorefront(p.shopId)}
                      className="text-xs font-semibold text-blue-600 hover:underline"
                    >
                      {p.shopName}
                    </button>
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-600">
                      {p.skuCode}
                    </span>
                  </div>

                  <button
                    onClick={() => openProduct(p.skuCode)}
                    className="mt-2 block text-left text-base font-bold text-slate-900 hover:text-blue-700"
                  >
                    {p.name}
                  </button>

                  <div className="mt-2 flex items-baseline gap-2">
                    <span className="text-lg font-extrabold text-blue-700">
                      {formatVND(p.resolvedPrice)}
                    </span>
                    <span className="text-xs text-slate-500">/ {p.unit}</span>
                    {p.resolvedPrice < p.basePrice && (
                      <span className="text-xs text-slate-400 line-through">
                        {formatVND(p.basePrice)}
                      </span>
                    )}
                  </div>

                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${badge.cls}`}>
                      {badge.label}
                    </span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] text-slate-700">
                      MOQ: {p.moq} · Bước: {p.orderIncrement}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                        p.availableQty <= 5
                          ? 'bg-red-100 text-red-700'
                          : 'bg-emerald-50 text-emerald-700'
                      }`}
                    >
                      Kho: {p.availableQty}
                    </span>
                  </div>
                </div>

                <div className="mt-4 flex gap-2 border-t border-slate-100 pt-3">
                  <button
                    onClick={() => openProduct(p.skuCode)}
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Package className="mr-1 inline h-3.5 w-3.5" />
                    Xem bảng giá
                  </button>
                  <button
                    onClick={() => handleQuickAdd(p)}
                    disabled={p.availableQty < p.moq}
                    className="flex-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:bg-slate-300"
                  >
                    <ShoppingBag className="mr-1 inline h-3.5 w-3.5" />
                    Thêm ({p.moq})
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
