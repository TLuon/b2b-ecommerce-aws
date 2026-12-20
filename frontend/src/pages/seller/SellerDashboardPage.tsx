import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bell,
  Box,
  CheckCircle2,
  Download,
  Package,
  Receipt,
  RefreshCw,
  Truck,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { StatusBadge, formatVnd } from '../../components/ui/StatusBadge';
import { SellerDashboardSummary, ecosystemApi } from '../../services/ecosystemApi';
import { apiRequest } from '../../services/httpClient';
import { useAuthStore } from '../../stores/authStore';
import { exportToCsv } from '../../utils/csvExport';

export const SellerDashboardPage: React.FC = () => {
  const { authUser } = useAuthStore();
  const shopId = authUser?.shopId || '';

  const [summary, setSummary] = useState<SellerDashboardSummary | null>(null);
  const [notifications, setNotifications] = useState<Array<Record<string, unknown>>>([]);
  const [settlements, setSettlements] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(false);

  const loadData = useCallback(async () => {
    if (!shopId) return;
    setLoading(true);
    try {
      const [sumRes, notifRes, settleRes] = await Promise.all([
        ecosystemApi.sellerDashboardSummary(),
        apiRequest<{ notifications: Array<Record<string, unknown>> }>(
          `/api/v1/shops/${encodeURIComponent(shopId)}/notifications`,
        ),
        apiRequest<{ settlements: Array<Record<string, unknown>> }>(
          `/api/v1/shops/${encodeURIComponent(shopId)}/settlements`,
        ),
      ]);
      setSummary(sumRes);
      setNotifications(notifRes.notifications || []);
      setSettlements(settleRes.settlements || []);
    } catch {
      // Ignore partial load failures
    } finally {
      setLoading(false);
    }
  }, [shopId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleMarkNotifRead = async (notifId: string) => {
    if (!shopId) return;
    try {
      await apiRequest(
        `/api/v1/shops/${encodeURIComponent(shopId)}/notifications/${encodeURIComponent(notifId)}/read`,
        { method: 'PATCH' },
      );
      loadData();
    } catch {
      // Ignore
    }
  };

  const handleExportSettlementsCsv = () => {
    exportToCsv(
      `doi-soat-${shopId || 'shop'}.csv`,
      ['Ma doi soat', 'Ma don', 'So hoa don', 'Doanh thu gop', 'Hoa hong san', 'Tru tranh chap', 'Thuc nhan', 'Trang thai'],
      settlements.map((s) => [
        String(s.settlement_id || ''),
        String(s.order_id || ''),
        String(s.invoice_number || ''),
        Number(s.gross_amount ?? s.gross_total ?? 0),
        Number(s.commission_amount ?? s.commission_fee ?? 0),
        Number(s.dispute_deduction ?? 0),
        Number(s.net_payout ?? 0),
        String(s.status || 'PENDING_PAYOUT'),
      ]),
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold text-slate-900">
            Tổng quan Gian hàng — {summary?.shopName || shopId}
          </h1>
          <p className="text-xs text-slate-500">
            Dữ liệu cách ly riêng cho gian hàng {shopId}: đơn mới, thông báo & đối soát doanh thu.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link to="/seller/orders">
            <Button variant="primary" size="sm" leftIcon={<Truck className="h-3.5 w-3.5" />}>
              Xử lý Đơn hàng
            </Button>
          </Link>
          <Button
            variant="ghost"
            size="sm"
            loading={loading}
            onClick={loadData}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Làm mới
          </Button>
        </div>
      </div>

      {/* 4 KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link
          to="/seller/orders"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs hover:border-orange-300"
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Đơn chờ đóng gói</span>
            <Package className="h-4 w-4 text-orange-600" />
          </div>
          <p className="mt-2 text-2xl font-extrabold text-slate-900 tabular-nums">
            {summary?.pendingOrdersCount ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Đang giao: {summary?.inTransitOrdersCount ?? 0} · Đã giao: {summary?.deliveredOrdersCount ?? 0}
          </p>
        </Link>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Doanh thu gộp Shop</span>
            <Receipt className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-extrabold text-emerald-600 tabular-nums">
            {formatVnd(summary?.totalRevenue ?? 0)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            Đã chi trả: {formatVnd(summary?.paidOutAmount ?? 0)}
          </p>
        </div>

        <Link
          to="/seller/settlements"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs hover:border-orange-300"
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Tiền chờ đối soát</span>
            <CheckCircle2 className="h-4 w-4 text-blue-600" />
          </div>
          <p className="mt-2 text-2xl font-extrabold text-blue-700 tabular-nums">
            {formatVnd(summary?.pendingSettlementAmount ?? 0)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">Chờ Admin Sàn chi trả Payout</p>
        </Link>

        <Link
          to="/seller/products"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs hover:border-orange-300"
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Sản phẩm của Shop</span>
            <Box className="h-4 w-4 text-amber-600" />
          </div>
          <p className="mt-2 text-2xl font-extrabold text-slate-900 tabular-nums">
            {summary?.totalProductsCount ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-amber-600 font-semibold">
            Chờ Admin duyệt: {summary?.pendingProductApprovalsCount ?? 0}
          </p>
        </Link>
      </div>

      {/* Two columns: Shop Notifications Bell + Settlements with CSV */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Bell className="h-4 w-4 text-orange-600" />
              Thông báo đơn mới ({summary?.unreadNotificationsCount ?? 0} chưa đọc)
            </h2>
          </div>
          {notifications.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-400">Chưa có thông báo mới.</p>
          ) : (
            <div className="max-h-80 space-y-2 overflow-y-auto">
              {notifications.slice(0, 8).map((n) => (
                <div
                  key={String(n.notification_id)}
                  className={`rounded-lg border p-3 text-xs ${
                    n.is_read
                      ? 'border-slate-100 bg-slate-50 text-slate-500'
                      : 'border-orange-200 bg-orange-50/70 text-slate-900'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-bold">{String(n.title || '')}</span>
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => handleMarkNotifRead(String(n.notification_id))}
                        className="shrink-0 text-[11px] font-semibold text-orange-600 hover:underline"
                      >
                        Đã đọc
                      </button>
                    )}
                  </div>
                  <p className="mt-1 text-[11px]">{String(n.message || '')}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-7">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900">Đối soát Doanh thu Gian hàng</h2>
            <Button
              size="sm"
              variant="secondary-outline"
              leftIcon={<Download className="h-3.5 w-3.5" />}
              onClick={handleExportSettlementsCsv}
              disabled={settlements.length === 0}
            >
              Xuất CSV Đối soát
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Mã đơn</th>
                  <th className="px-3 py-2 text-right">Doanh thu gộp</th>
                  <th className="px-3 py-2 text-right">Hoa hồng</th>
                  <th className="px-3 py-2 text-right">Thực nhận</th>
                  <th className="px-3 py-2">Trạng thái</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {settlements.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-3 py-6 text-center text-slate-400">
                      Chưa có bản ghi đối soát nào.
                    </td>
                  </tr>
                ) : (
                  settlements.slice(0, 8).map((s, idx) => (
                    <tr key={idx} className="hover:bg-slate-50/70">
                      <td className="px-3 py-2.5 font-semibold text-slate-800">{String(s.order_id || '')}</td>
                      <td className="px-3 py-2.5 text-right tabular-nums">
                        {formatVnd(Number(s.gross_amount ?? s.gross_total ?? 0))}
                      </td>
                      <td className="px-3 py-2.5 text-right text-slate-500 tabular-nums">
                        -{formatVnd(Number(s.commission_amount ?? s.commission_fee ?? 0))}
                      </td>
                      <td className="px-3 py-2.5 text-right font-bold text-emerald-600 tabular-nums">
                        {formatVnd(Number(s.net_payout ?? 0))}
                      </td>
                      <td className="px-3 py-2.5">
                        <StatusBadge status={String(s.status || 'PENDING_PAYOUT')} />
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
