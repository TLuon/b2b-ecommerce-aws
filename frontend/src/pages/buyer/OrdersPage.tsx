import React, { useCallback, useEffect, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Copy,
  Eye,
  Printer,
  QrCode,
  ReceiptText,
  Search,
  X,
  XCircle,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { ConfirmReasonModal } from '../../components/ui/ConfirmReasonModal';
import { StatusBadge, formatVnd } from '../../components/ui/StatusBadge';
import { PaginationMeta, VietQRPayload, ecosystemApi } from '../../services/ecosystemApi';
import { apiRequest } from '../../services/httpClient';
import { useAuthStore } from '../../stores/authStore';
import { useWalletStore } from '../../stores/walletStore';

interface OrderRow {
  order_id: string;
  order_status: string;
  payment_method: string;
  grand_total?: number;
  total_amount?: number;
  shop_ids?: string[];
  created_at?: number;
}

const STATUS_TABS = [
  { key: '', label: 'Tất cả' },
  { key: 'AWAITING_PAYMENT', label: 'Chờ chuyển khoản' },
  { key: 'CONFIRMED', label: 'Đã xác nhận' },
  { key: 'CANCELLED_BY_BUYER', label: 'Khách đã hủy' },
  { key: 'CANCELLED_COMPENSATED', label: 'Đã hủy (Rollback)' },
];

export const OrdersPage: React.FC = () => {
  const { authUser } = useAuthStore();
  const { fetchWallet } = useWalletStore();

  const [orders, setOrders] = useState<OrderRow[]>([]);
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
  const [banner, setBanner] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Detail & Saga modal
  const [detailData, setDetailData] = useState<Record<string, unknown> | null>(null);

  // VietQR modal
  const [qrModal, setQrModal] = useState<{ orderId: string; qr: VietQRPayload } | null>(null);
  const [confirmingQr, setConfirmingQr] = useState(false);

  // Cancel modal
  const [cancelOrderId, setCancelOrderId] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);

  // VAT Invoice modal
  const [invoiceModal, setInvoiceModal] = useState<{
    orderId: string;
    buyer: Record<string, unknown>;
    invoices: Array<Record<string, unknown>>;
  } | null>(null);

  const loadOrders = useCallback(async () => {
    if (!authUser?.companyId) return;
    setLoading(true);
    try {
      const res = await ecosystemApi.listOrders({
        companyId: authUser.companyId,
        status: statusFilter || undefined,
        search: search.trim() || undefined,
        page,
        pageSize: 10,
      });
      setOrders(res.orders as unknown as OrderRow[]);
      setPagination(res.pagination);
    } catch (e) {
      setBanner({
        type: 'err',
        text: e instanceof Error ? e.message : 'Không thể tải danh sách đơn hàng.',
      });
    } finally {
      setLoading(false);
    }
  }, [authUser?.companyId, statusFilter, search, page]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const handleViewDetail = async (orderId: string) => {
    try {
      const data = await apiRequest<Record<string, unknown>>(
        `/api/v1/orders/${encodeURIComponent(orderId)}`,
      );
      setDetailData(data);
    } catch (e) {
      setBanner({ type: 'err', text: e instanceof Error ? e.message : 'Lỗi tải chi tiết đơn.' });
    }
  };

  const handleOpenVietQR = async (orderId: string) => {
    try {
      const qr = await apiRequest<VietQRPayload>(
        `/api/v1/orders/${encodeURIComponent(orderId)}/vietqr`,
      );
      setQrModal({ orderId, qr });
    } catch (e) {
      setBanner({ type: 'err', text: e instanceof Error ? e.message : 'Không lấy được VietQR.' });
    }
  };

  const handleConfirmTransfer = async () => {
    if (!qrModal) return;
    setConfirmingQr(true);
    try {
      await apiRequest(`/api/v1/orders/${encodeURIComponent(qrModal.orderId)}/confirm-transfer`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setBanner({
        type: 'ok',
        text: `Đã xác nhận chuyển khoản VietQR cho đơn ${qrModal.orderId}. Đơn hàng đã chuyển sang CONFIRMED.`,
      });
      setQrModal(null);
      loadOrders();
      fetchWallet();
    } catch (e) {
      setBanner({ type: 'err', text: e instanceof Error ? e.message : 'Xác nhận chuyển khoản thất bại.' });
    } finally {
      setConfirmingQr(false);
    }
  };

  const handleConfirmCancel = async (reason: string) => {
    if (!cancelOrderId) return;
    setCancelling(true);
    try {
      const res = await ecosystemApi.cancelOrder(cancelOrderId, reason);
      setBanner({
        type: 'ok',
        text: `Đã hủy đơn ${res.orderId} (Saga C3→C2→C1 hoàn tiền/trả tồn kho & thông báo ${res.notifiedShops.length} Shop).`,
      });
      setCancelOrderId(null);
      loadOrders();
      fetchWallet();
    } catch (e) {
      setBanner({ type: 'err', text: e instanceof Error ? e.message : 'Không thể hủy đơn hàng.' });
      setCancelOrderId(null);
    } finally {
      setCancelling(false);
    }
  };

  const handleViewInvoices = async (orderId: string) => {
    try {
      const res = await ecosystemApi.getOrderInvoices(orderId);
      setInvoiceModal({
        orderId: res.orderId,
        buyer: res.buyer,
        invoices: res.invoices,
      });
    } catch (e) {
      setBanner({ type: 'err', text: e instanceof Error ? e.message : 'Không tải được Hóa đơn VAT.' });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold text-slate-900">Đơn hàng & Hóa đơn VAT B2B</h1>
          <p className="text-xs text-slate-500">
            Theo dõi trạng thái Saga, quét lại VietQR Vietcombank (9344566957), hủy đơn hoàn tiền hoặc in Hóa đơn VAT.
          </p>
        </div>
      </div>

      {banner && (
        <div
          className={`flex items-center justify-between rounded-xl border px-4 py-3 text-xs font-medium ${
            banner.type === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          <span>{banner.text}</span>
          <button type="button" onClick={() => setBanner(null)} className="ml-3 opacity-70 hover:opacity-100">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
        {/* Filter Tabs & Search */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-4">
          <div className="flex flex-wrap gap-1.5">
            {STATUS_TABS.map((t) => (
              <button
                key={t.key}
                type="button"
                onClick={() => {
                  setStatusFilter(t.key);
                  setPage(1);
                }}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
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
              placeholder="Tìm theo mã đơn..."
              className="w-full rounded-lg border border-slate-200 py-1.5 pl-8 pr-3 text-xs focus:border-orange-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Orders Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Mã đơn</th>
                <th className="px-4 py-3">Shop tham gia</th>
                <th className="px-4 py-3">Thanh toán</th>
                <th className="px-4 py-3 text-right">Tổng tiền</th>
                <th className="px-4 py-3">Trạng thái</th>
                <th className="px-4 py-3 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                    Đang tải đơn hàng...
                  </td>
                </tr>
              ) : orders.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                    Chưa có đơn hàng nào phù hợp.
                  </td>
                </tr>
              ) : (
                orders.map((o) => {
                  const total = Number(o.grand_total ?? o.total_amount ?? 0);
                  const canCancel =
                    o.order_status === 'AWAITING_PAYMENT' ||
                    o.order_status === 'AWAITING_TRANSFER' ||
                    o.order_status === 'CONFIRMED';
                  return (
                    <tr key={o.order_id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3 font-bold text-slate-900">{o.order_id}</td>
                      <td className="px-4 py-3 text-slate-600">
                        {(o.shop_ids || []).join(', ') || '—'}
                      </td>
                      <td className="px-4 py-3 font-medium text-slate-700">{o.payment_method}</td>
                      <td className="px-4 py-3 text-right font-bold text-orange-600 tabular-nums">
                        {formatVnd(total)}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={o.order_status} />
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap justify-end gap-1.5">
                          <Button
                            size="sm"
                            variant="ghost"
                            leftIcon={<Eye className="h-3.5 w-3.5" />}
                            onClick={() => handleViewDetail(o.order_id)}
                          >
                            Chi tiết
                          </Button>
                          {(o.order_status === 'AWAITING_PAYMENT' ||
                            o.order_status === 'AWAITING_TRANSFER') && (
                            <Button
                              size="sm"
                              variant="secondary-outline"
                              leftIcon={<QrCode className="h-3.5 w-3.5" />}
                              onClick={() => handleOpenVietQR(o.order_id)}
                            >
                              Quét VietQR
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="ghost"
                            leftIcon={<ReceiptText className="h-3.5 w-3.5 text-blue-600" />}
                            onClick={() => handleViewInvoices(o.order_id)}
                          >
                            Hóa đơn VAT
                          </Button>
                          {canCancel && (
                            <Button
                              size="sm"
                              variant="danger-outline"
                              leftIcon={<XCircle className="h-3.5 w-3.5" />}
                              onClick={() => setCancelOrderId(o.order_id)}
                            >
                              Hủy đơn
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar (10 rows/page) */}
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

      {/* Order Detail & Saga Trace Modal */}
      {detailData && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900">
                Chi tiết Đơn hàng & Tiến trình Saga
              </h3>
              <button type="button" onClick={() => setDetailData(null)} className="text-slate-400 hover:text-slate-700">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-4 space-y-4 text-xs">
              <div>
                <h4 className="mb-1.5 font-bold text-slate-800">Danh sách sản phẩm</h4>
                <div className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                  {((detailData.items as Array<Record<string, unknown>>) || []).map((it, idx) => (
                    <div key={idx} className="flex items-center justify-between px-3 py-2">
                      <div>
                        <span className="font-semibold text-slate-900">{String(it.sku_code)}</span>{' '}
                        <span className="text-slate-500">({String(it.shop_id)}) × {String(it.qty)}</span>
                      </div>
                      <span className="font-semibold text-orange-600 tabular-nums">
                        {formatVnd(Number(it.line_total || it.line_subtotal || 0))}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h4 className="mb-1.5 font-bold text-slate-800">Log thực thi Saga</h4>
                <div className="space-y-1">
                  {((detailData.sagaTrace as Array<Record<string, unknown>>) || []).map((st, idx) => (
                    <div key={idx} className="flex items-center justify-between rounded bg-slate-50 px-3 py-1.5">
                      <span className="font-medium text-slate-700">
                        S{String(st.seq ?? idx)}: {String(st.step_name)}
                      </span>
                      <StatusBadge status={String(st.status)} />
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* VietQR Payment Modal */}
      {qrModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-lg rounded-2xl border border-blue-200 bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900">
                Thanh toán VietQR — Đơn {qrModal.orderId}
              </h3>
              <button type="button" onClick={() => setQrModal(null)} className="text-slate-400 hover:text-slate-700">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 items-center">
              <img
                src={qrModal.qr.vietqrUrl}
                alt="VietQR Vietcombank"
                className="mx-auto w-52 rounded-xl border border-slate-200 p-1"
              />
              <div className="space-y-2 text-xs">
                <div>
                  <span className="text-slate-500">Ngân hàng:</span>
                  <div className="font-bold text-slate-900">Vietcombank</div>
                </div>
                <div>
                  <span className="text-slate-500">Số tài khoản:</span>
                  <div className="flex items-center gap-1.5 font-bold text-blue-700">
                    <span>{qrModal.qr.accountNo}</span>
                    <button
                      type="button"
                      onClick={() => navigator.clipboard?.writeText(qrModal.qr.accountNo)}
                      className="text-slate-400 hover:text-blue-600"
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Chủ tài khoản:</span>
                  <div className="font-bold text-slate-900">{qrModal.qr.accountName}</div>
                </div>
                <div>
                  <span className="text-slate-500">Số tiền:</span>
                  <div className="text-base font-extrabold text-orange-600 tabular-nums">
                    {formatVnd(qrModal.qr.amount)}
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Nội dung CK:</span>
                  <div className="font-bold text-slate-900">{qrModal.qr.memo}</div>
                </div>
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setQrModal(null)}>
                Đóng
              </Button>
              <Button variant="success" loading={confirmingQr} onClick={handleConfirmTransfer}>
                Tôi đã chuyển khoản (Xác nhận)
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* VAT Invoice Print/PDF Modal */}
      {invoiceModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3 print:hidden">
              <h3 className="text-base font-bold text-slate-900">
                Hóa đơn Giá trị Gia tăng (VAT) — Đơn {invoiceModal.orderId}
              </h3>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="primary"
                  leftIcon={<Printer className="h-3.5 w-3.5" />}
                  onClick={() => window.print()}
                >
                  In / Lưu PDF
                </Button>
                <button type="button" onClick={() => setInvoiceModal(null)} className="text-slate-400 hover:text-slate-700">
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            <div className="mt-4 space-y-6">
              {invoiceModal.invoices.map((inv, idx) => {
                const seller = (inv.seller || {}) as Record<string, unknown>;
                const items = (inv.items || []) as Array<Record<string, unknown>>;
                return (
                  <div key={idx} className="rounded-xl border border-slate-300 p-5 text-xs">
                    <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-3">
                      <div>
                        <div className="text-sm font-extrabold text-slate-900">
                          HÓA ĐƠN GIÁ TRỊ GIA TĂNG (VAT)
                        </div>
                        <div className="text-slate-500">
                          Số hóa đơn:{' '}
                          <span className="font-bold text-orange-600">
                            {String(inv.invoiceNumber || 'Chờ Shop xuất khi giao hàng')}
                          </span>
                        </div>
                      </div>
                      <StatusBadge status={String(inv.shipmentStatus || 'PACKING')} />
                    </div>

                    <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
                      <div className="rounded-lg bg-slate-50 p-3">
                        <div className="font-bold text-slate-700">Đơn vị bán (Shop)</div>
                        <div className="mt-1 font-semibold text-slate-900">{String(seller.shopName || '')}</div>
                        <div>MST: {String(seller.taxCode || '—')}</div>
                        <div>Địa chỉ: {String(seller.address || 'TP.HCM')}</div>
                      </div>
                      <div className="rounded-lg bg-slate-50 p-3">
                        <div className="font-bold text-slate-700">Đơn vị mua (Doanh nghiệp)</div>
                        <div className="mt-1 font-semibold text-slate-900">
                          {String(invoiceModal.buyer.companyName || '')}
                        </div>
                        <div>MST: {String(invoiceModal.buyer.taxCode || '—')}</div>
                        <div>Email nhận HĐ: {String(invoiceModal.buyer.invoiceEmail || '—')}</div>
                      </div>
                    </div>

                    <table className="mt-4 w-full border-collapse text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50 text-[11px] text-slate-500">
                          <th className="py-2 px-2">Mã SKU</th>
                          <th className="py-2 px-2">SL</th>
                          <th className="py-2 px-2 text-right">Đơn giá</th>
                          <th className="py-2 px-2 text-right">Thành tiền (gồm VAT)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((it, i) => (
                          <tr key={i}>
                            <td className="py-2 px-2 font-semibold">{String(it.sku_code)}</td>
                            <td className="py-2 px-2">{String(it.qty)}</td>
                            <td className="py-2 px-2 text-right tabular-nums">
                              {formatVnd(Number(it.unit_price || 0))}
                            </td>
                            <td className="py-2 px-2 text-right font-semibold tabular-nums">
                              {formatVnd(Number(it.line_total || it.line_subtotal || 0))}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>

                    <div className="mt-3 flex flex-col items-end space-y-1 border-t border-slate-200 pt-3 tabular-nums">
                      <div>Tạm tính: {formatVnd(Number(inv.subtotal || 0))}</div>
                      <div>Thuế VAT: {formatVnd(Number(inv.vatAmount || 0))}</div>
                      <div className="text-sm font-extrabold text-orange-600">
                        Tổng cộng: {formatVnd(Number(inv.totalAmount || 0))}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      <ConfirmReasonModal
        open={cancelOrderId !== null}
        title={`Hủy đơn hàng ${cancelOrderId || ''}`}
        description="Hệ thống sẽ tự động hoàn tiền vào Ví / nhả hạn mức Net-30, trả tồn kho và thông báo cho các Shop liên quan."
        placeholder="Nhập lý do hủy đơn (VD: Đặt nhầm số lượng)..."
        confirmLabel="Xác nhận Hủy đơn"
        loading={cancelling}
        onClose={() => setCancelOrderId(null)}
        onConfirm={handleConfirmCancel}
      />
    </div>
  );
};
