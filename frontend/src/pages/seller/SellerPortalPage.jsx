import React, { useEffect, useState } from 'react'
import {
  BellRing,
  CheckCircle2,
  Download,
  FileText,
  PackageCheck,
  Receipt,
  Truck,
} from 'lucide-react'
import { api, formatVND } from '../../services/api'
import { useAppStore } from '../../stores/useAppStore'
import { useAuthStore } from '../../stores/authStore'
import { exportToCsv } from '../../utils/csvExport'

const SHOP_LIST = [
  { id: 'SHOP-ANPHAT', label: 'An Phát (VPP)' },
  { id: 'SHOP-MINHLONG', label: 'Minh Long (In ấn)' },
  { id: 'SHOP-HOANGGIA', label: 'Hoàng Gia (Nội thất)' },
]

export default function SellerPortalPage() {
  const authUser = useAuthStore((s) => s.authUser)
  const lockedShopId = authUser?.role === 'SHOP_OWNER' && authUser?.shopId ? authUser.shopId : null
  const {
    selectedShopId,
    notifications,
    unreadCount,
    toastNotification,
    pollShopNotifications,
    dismissToast,
  } = useAppStore()

  const [shopId, setShopId] = useState(lockedShopId || selectedShopId || 'SHOP-ANPHAT')
  const [shipments, setShipments] = useState([])
  const [settlementData, setSettlementData] = useState({ settlements: [], summary: {} })
  const [bannerMsg, setBannerMsg] = useState('')

  useEffect(() => {
    if (lockedShopId) {
      setShopId(lockedShopId)
    } else if (selectedShopId) {
      setShopId(selectedShopId)
    }
  }, [lockedShopId, selectedShopId])

  const loadShopData = async (sid) => {
    try {
      const [sRes, stlRes] = await Promise.all([
        api.getShopShipments(sid),
        api.getShopSettlements(sid),
      ])
      setShipments(sRes.shipments || [])
      setSettlementData(stlRes)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadShopData(shopId)
    pollShopNotifications(shopId)
    const timer = setInterval(() => {
      pollShopNotifications(shopId)
      loadShopData(shopId)
    }, 3000)
    return () => clearInterval(timer)
  }, [shopId])

  const handleMarkRead = async (notifId) => {
    await api.markNotificationRead(shopId, notifId)
    pollShopNotifications(shopId)
  }

  const handleShipTransit = async (shipId) => {
    await api.updateShipmentStatus(shopId, shipId, 'IN_TRANSIT')
    setBannerMsg(`Lô giao ${shipId} đã chuyển sang trạng thái ĐANG VẬN CHUYỂN (IN_TRANSIT).`)
    loadShopData(shopId)
  }

  const handleDeliver = async (shipId) => {
    const res = await api.deliverShipment(shopId, shipId, 'Đại diện doanh nghiệp nhận hàng')
    setBannerMsg(
      `Giao thành công ${shipId}! Đã tự động xuất Hóa đơn GTGT ${res.invoice.invoiceNumber} & ghi đối soát thực nhận ${formatVND(res.settlement.net_payout)}.`
    )
    loadShopData(shopId)
  }

  return (
    <div className="space-y-6">
      {/* Realtime Popup Toast */}
      {toastNotification && (
        <div className="flex items-center justify-between gap-4 rounded-2xl border-2 border-amber-400 bg-amber-50 p-4 shadow-md">
          <div className="flex items-center gap-3">
            <BellRing className="h-6 w-6 animate-bounce text-amber-600" />
            <div>
              <div className="text-sm font-bold text-amber-950">{toastNotification.title}</div>
              <div className="text-xs text-amber-800">{toastNotification.message}</div>
            </div>
          </div>
          <button
            onClick={dismissToast}
            className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-bold text-white"
          >
            Đã nhận
          </button>
        </div>
      )}

      {/* Header + Shop Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">
            Vận Đơn, Chuông Báo &amp; Đối Soát ({shopId})
          </h1>
          <p className="text-sm text-slate-500">
            Theo dõi đơn hàng mới, bàn giao vận chuyển, xuất hóa đơn GTGT và đối soát doanh thu.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() =>
              exportToCsv(
                `van-don-${shopId}.csv`,
                ['Mã Vận Đơn', 'Mã Đơn Hàng', 'Công Ty', 'Trạng Thái', 'Tổng Tiền', 'Số Hóa Đơn VAT'],
                shipments.map((sh) => [
                  sh.shipment_id,
                  sh.order_id,
                  sh.company_id,
                  sh.status,
                  sh.total_amount,
                  sh.invoice_number || '',
                ]),
              )
            }
            disabled={shipments.length === 0}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5" /> Xuất CSV Vận Đơn
          </button>
          {!lockedShopId && (
            <div className="flex gap-1.5">
              {SHOP_LIST.map((s) => (
                <button
                  key={s.id}
                  onClick={() => setShopId(s.id)}
                  className={`rounded-xl px-3 py-2 text-xs font-bold ${
                    shopId === s.id
                      ? 'bg-[#EE4D2D] text-white shadow-sm'
                      : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                  }`}
                >
                  {s.label}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {bannerMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm font-medium text-emerald-800">
          {bannerMsg}
        </div>
      )}

      {/* KPI Summary */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs text-slate-500">Thông báo đơn mới chưa đọc</div>
          <div className="mt-1 text-2xl font-extrabold text-red-600">{unreadCount}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs text-slate-500">Tổng hoa hồng sàn đã trừ</div>
          <div className="mt-1 text-2xl font-extrabold text-amber-700">
            {formatVND(settlementData.summary?.totalCommission || 0)}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs text-slate-500">Doanh thu thực nhận (Net Payout)</div>
          <div className="mt-1 text-2xl font-extrabold text-emerald-700">
            {formatVND(settlementData.summary?.totalNetPayout || 0)}
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Shipments & VAT Invoice Generation */}
        <div className="space-y-4 lg:col-span-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <PackageCheck className="h-5 w-5 text-blue-600" />
              Lô giao hàng của {shopId} ({shipments.length})
            </h2>

            {shipments.length === 0 ? (
              <p className="mt-3 text-sm text-slate-500">Chưa có lô giao nào cho shop này.</p>
            ) : (
              <div className="mt-4 space-y-3">
                {shipments.map((sh) => (
                  <div
                    key={sh.shipment_id}
                    className="rounded-xl border border-slate-200 bg-slate-50 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="font-mono text-sm font-bold text-slate-900">
                          {sh.shipment_id}{' '}
                          <span className="font-normal text-slate-500">(Đơn {sh.order_id})</span>
                        </div>
                        <div className="text-xs text-slate-600">
                          Tiền hàng: {formatVND(sh.subtotal)} · VAT: {formatVND(sh.vat_amount)} · Tổng:{' '}
                          <strong className="text-[#EE4D2D]">{formatVND(sh.total_amount)}</strong>
                        </div>
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-1 text-xs font-bold ${
                          sh.status === 'DELIVERED'
                            ? 'bg-emerald-100 text-emerald-800'
                            : sh.status === 'IN_TRANSIT'
                            ? 'bg-blue-100 text-blue-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {sh.status}
                      </span>
                    </div>

                    {sh.invoice_number && (
                      <div className="mt-2 flex items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800">
                        <FileText className="h-4 w-4" />
                        Hóa đơn GTGT điện tử: <span className="font-mono">{sh.invoice_number}</span>
                      </div>
                    )}

                    <div className="mt-3 flex flex-wrap gap-2">
                      {sh.status === 'PACKING' && (
                        <button
                          onClick={() => handleShipTransit(sh.shipment_id)}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-[#EE4D2D] px-3 py-1.5 text-xs font-bold text-white hover:bg-orange-600"
                        >
                          <Truck className="h-4 w-4" />
                          Bàn giao vận chuyển (IN_TRANSIT)
                        </button>
                      )}
                      {sh.status !== 'DELIVERED' && (
                        <button
                          onClick={() => handleDeliver(sh.shipment_id)}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
                        >
                          <CheckCircle2 className="h-4 w-4" />
                          Giao thành công → Xuất Hóa đơn GTGT &amp; Đối soát
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Settlements Ledger */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Receipt className="h-5 w-5 text-emerald-600" />
              Sổ Đối Soát Doanh Thu (Trừ hoa hồng sàn)
            </h2>
            {(settlementData.settlements || []).length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">Chưa có bản ghi đối soát nào.</p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Đơn / Hóa đơn</th>
                      <th className="px-3 py-2">Tổng thu</th>
                      <th className="px-3 py-2">Hoa hồng</th>
                      <th className="px-3 py-2">Thực nhận</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {settlementData.settlements.map((stl) => (
                      <tr key={stl.settlement_id}>
                        <td className="px-3 py-2 font-mono">
                          <div>{stl.order_id}</div>
                          <div className="text-[11px] text-emerald-700">{stl.invoice_number}</div>
                        </td>
                        <td className="px-3 py-2">
                          {formatVND(stl.gross_amount ?? stl.gross_total ?? 0)}
                        </td>
                        <td className="px-3 py-2 text-red-600">
                          −{formatVND(stl.commission_amount ?? stl.commission_fee ?? 0)} (
                          {Math.round(Number(stl.commission_rate || 0) * 100)}%)
                        </td>
                        <td className="px-3 py-2 font-bold text-emerald-700">
                          {formatVND(stl.net_payout ?? 0)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        {/* Bell Notifications Feed */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <BellRing className="h-5 w-5 text-amber-600" />
            Chuông Báo Đơn Mới ({notifications.length})
          </h2>
          {notifications.length === 0 ? (
            <p className="mt-3 text-xs text-slate-500">Chưa có thông báo nào.</p>
          ) : (
            <div className="mt-3 space-y-2.5">
              {notifications.map((n) => (
                <div
                  key={n.notification_id}
                  className={`rounded-xl border p-3 text-xs ${
                    n.is_read
                      ? 'border-slate-100 bg-slate-50 text-slate-600'
                      : 'border-amber-300 bg-amber-50 text-amber-950'
                  }`}
                >
                  <div className="font-bold">{n.title}</div>
                  <div className="mt-1">{n.message}</div>
                  {!n.is_read && (
                    <button
                      onClick={() => handleMarkRead(n.notification_id)}
                      className="mt-2 font-semibold text-[#EE4D2D] underline"
                    >
                      Đánh dấu đã đọc
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
