import React, { useEffect, useState } from 'react'
import { Building, MapPin, ShieldCheck, Store } from 'lucide-react'
import { api, formatVND } from '../../services/api'
import { useAppStore } from '../../stores/useAppStore'

export default function StorefrontPage() {
  const { selectedShopId, setPage, currentUser, openProduct, addToCart } = useAppStore()
  const [shops, setShops] = useState([])
  const [shopData, setShopData] = useState(null)
  const [activeId, setActiveId] = useState(selectedShopId || 'SHOP-ANPHAT')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (selectedShopId) setActiveId(selectedShopId)
  }, [selectedShopId])

  useEffect(() => {
    api.getShops().then((d) => setShops(d.shops || [])).catch(() => {})
  }, [])

  useEffect(() => {
    setLoading(true)
    api
      .getShopDetail(activeId, currentUser?.companyId)
      .then((d) => setShopData(d))
      .finally(() => setLoading(false))
  }, [activeId, currentUser?.companyId])

  return (
    <div className="space-y-6">
      {/* Shop Switcher Tabs */}
      <div className="flex flex-wrap gap-2">
        {shops.map((s) => (
          <button
            key={s.shop_id}
            onClick={() => setActiveId(s.shop_id)}
            className={`flex items-center gap-2 rounded-xl border px-4 py-2 text-sm font-semibold transition ${
              activeId === s.shop_id
                ? 'border-blue-600 bg-blue-600 text-white shadow-sm'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Store className="h-4 w-4" />
            {s.name}
          </button>
        ))}
      </div>

      {loading || !shopData ? (
        <div className="py-12 text-center text-sm text-slate-500">Đang tải gian hàng...</div>
      ) : (
        <>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Nhà cung cấp xác thực · {shopData.shop.status}
                </div>
                <h1 className="mt-2 text-2xl font-bold text-slate-900">{shopData.shop.name}</h1>
                <p className="mt-1 text-sm text-slate-600">{shopData.shop.description}</p>
              </div>
              <div className="space-y-1 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                <div className="flex items-center gap-1.5">
                  <Building className="h-4 w-4 text-slate-400" />
                  MST: <strong className="text-slate-900">{shopData.shop.tax_code}</strong>
                </div>
                <div className="flex items-center gap-1.5">
                  <MapPin className="h-4 w-4 text-slate-400" />
                  Kho: <strong className="text-slate-900">{(shopData.shop.warehouses || []).join(', ')}</strong>
                </div>
                <div>
                  Hoa hồng sàn: <strong>{Math.round(shopData.shop.commission_rate * 100)}%</strong>
                </div>
              </div>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {shopData.products.map((p) => (
              <div
                key={p.skuCode}
                className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div>
                  <div className="font-mono text-xs text-slate-500">{p.skuCode}</div>
                  <button
                    onClick={() => openProduct(p.skuCode)}
                    className="mt-1 block text-left text-base font-bold text-slate-900 hover:text-blue-700"
                  >
                    {p.name}
                  </button>
                  <div className="mt-2 text-lg font-extrabold text-blue-700">
                    {formatVND(p.resolvedPrice)}{' '}
                    <span className="text-xs font-normal text-slate-500">/ {p.unit}</span>
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    MOQ: {p.moq} · Bước nhảy: {p.orderIncrement} · Tồn kho: {p.availableQty}
                  </div>
                </div>
                <div className="mt-4 flex gap-2">
                  <button
                    onClick={() => openProduct(p.skuCode)}
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    Chi tiết &amp; MOQ
                  </button>
                  <button
                    onClick={async () => {
                      await addToCart(p.skuCode, p.moq)
                      setPage('cart')
                    }}
                    className="flex-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    Mua ngay ({p.moq})
                  </button>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
