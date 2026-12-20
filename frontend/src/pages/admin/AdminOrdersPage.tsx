import React, { useCallback, useEffect, useState } from 'react';
import { Activity, ChevronLeft, ChevronRight, Download, Search, X } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { StatusBadge, formatVnd } from '../../components/ui/StatusBadge';
import { PaginationMeta, ecosystemApi } from '../../services/ecosystemApi';
import { exportToCsv } from '../../utils/csvExport';

const ORDER_TABS = [
  { key: '', label: 'Tất cả' },
  { key: 'AWAITING_PAYMENT', label: 'Chờ chuyển khoản' },
  { key: 'CONFIRMED', label: 'Đã xác nhận' },
  { key: 'CANCELLED_BY_BUYER', label: 'Khách đã hủy' },
  { key: 'CANCELLED_COMPENSATED', label: 'Đã Rollback' },
];

export const AdminOrdersPage: React.FC = () => {
  const [orders, setOrders] = useState<Array<Record<string, unknown>>>([]);
  const [pagination, setPagination] = useState<PaginationMeta>({
    page: 1,
    pageSize: 10,
    totalItems: 0,
    totalPages: 0,
    hasPrev: false,
    hasNext: false,
  });
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);

  const [sagaModal, setSagaModal] = useState<{
    orderId: string;
    orderStatus: string;
    steps: Array<Record<string, unknown>>;
  } | null>(null);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    try {
      const res = await ecosystemApi.listOrders({
        status: statusFilter || undefined,
        search: search.trim() || undefined,
        page,
        pageSize: 10,
      });
      setOrders(res.orders);
      setPagination(res.pagination);
    } catch {
      // Ignore
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search, page]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const handleOpenSaga = async (orderId: string) => {
    try {
      const trace = await ecosystemApi.getSagaTrace(orderId);
      setSagaModal({
        orderId: trace.orderId,
        orderStatus: String(trace.orderStatus || trace.status || 'UNKNOWN'),
        steps: trace.steps || [],
      });
    } catch {
      setSagaModal({ orderId, orderStatus: 'NOT_FOUND', steps: [] });
    }
  };

  const handleExportCsv = () => {
    exportToCsv(
      `don-hang-toan-san-trang-${page}.csv`,
      ['Ma don', 'Cong ty mua', 'Shop', 'Phuong thuc', 'Tong tien', 'Trang thai'],
      orders.map((o) => [
        String(o.order_id || ''),
        String(o.company_id || ''),
        Array.isArray(o.shop_ids) ? o.shop_ids.join('; ') : '',
        String(o.payment_method || ''),
        Number(o.grand_total ?? o.total_amount ?? 0),
        String(o.order_status || ''),
      ]),
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold text-slate-900">Quản lý Đơn hàng Toàn sàn</h1>
          <p className="text-xs text-slate-500">
            Tra cứu đơn hàng đa Shop, truy vết từng bước Saga T0–T5 / C3–C1 và xuất báo cáo CSV.
          </p>
        </div>
        <Button
          size="sm"
          variant="secondary-outline"
          leftIcon={<Download className="h-3.5 w-3.5" />}
          onClick={handleExportCsv}
          disabled={orders.length === 0}
        >
          Xuất CSV Đơn hàng
        </Button>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-4">
          <div className="flex flex-wrap gap-1.5">
            {ORDER_TABS.map((t) => (
              <button
                key={t.key}
                type="button"
                onClick={() => {
                  setStatusFilter(t.key);
                  setPage(1);
                }}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  statusFilter === t.key
                    ? 'bg-orange-600 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Tìm mã đơn..."
              className="w-full rounded-lg border border-slate-200 py-1.5 pl-8 pr-3 text-xs focus:border-orange-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Mã đơn</th>
                <th className="px-4 py-3">Công ty mua</th>
                <th className="px-4 py-3">Shop</th>
                <th className="px-4 py-3">Thanh toán</th>
                <th className="px-4 py-3 text-right">Tổng tiền</th>
                <th className="px-4 py-3">Trạng thái</th>
                <th className="px-4 py-3 text-right">Truy vết</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    Đang tải đơn hàng...
                  </td>
                </tr>
              ) : orders.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    Không có đơn hàng nào.
                  </td>
                </tr>
              ) : (
                orders.map((o) => (
                  <tr key={String(o.order_id)} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-bold text-slate-900">{String(o.order_id)}</td>
                    <td className="px-4 py-3 text-slate-700">{String(o.company_id || '')}</td>
                    <td className="px-4 py-3 text-slate-600">
                      {Array.isArray(o.shop_ids) ? o.shop_ids.join(', ') : '—'}
                    </td>
                    <td className="px-4 py-3">{String(o.payment_method || '')}</td>
                    <td className="px-4 py-3 text-right font-bold text-orange-600 tabular-nums">
                      {formatVnd(Number(o.grand_total ?? o.total_amount ?? 0))}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={String(o.order_status || '')} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button
                        size="sm"
                        variant="ghost"
                        leftIcon={<Activity className="h-3.5 w-3.5 text-blue-600" />}
                        onClick={() => handleOpenSaga(String(o.order_id))}
                      >
                        Truy vết Saga
                      </Button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
          <span>
            Tổng {pagination.totalItems} đơn — Trang {pagination.page}/{Math.max(1, pagination.totalPages)}
          </span>
          <div className="flex items-center gap-1.5">
            <Button
              size="sm"
              variant="ghost"
              disabled={!pagination.hasPrev}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
            >
              Trước
            </Button>
            <Button
              size="sm"
              variant="ghost"
              disabled={!pagination.hasNext}
              onClick={() => setPage((p) => p + 1)}
              leftIcon={<ChevronRight className="h-3.5 w-3.5" />}
            >
              Sau
            </Button>
          </div>
        </div>
      </div>

      {sagaModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900">Saga Trace — {sagaModal.orderId}</h3>
                <div className="mt-1">
                  <StatusBadge status={sagaModal.orderStatus} />
                </div>
              </div>
              <button type="button" onClick={() => setSagaModal(null)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>
            <div className="mt-4 max-h-72 space-y-2 overflow-y-auto text-xs">
              {sagaModal.steps.length === 0 ? (
                <p className="py-4 text-center text-slate-400">Không có log Saga cho đơn này.</p>
              ) : (
                sagaModal.steps.map((s, idx) => (
                  <div key={idx} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                    <span className="font-semibold text-slate-800">
                      S{String(s.seq ?? idx)}: {String(s.step_name || 'Step')}
                    </span>
                    <StatusBadge status={String(s.status || 'SUCCEEDED')} />
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
