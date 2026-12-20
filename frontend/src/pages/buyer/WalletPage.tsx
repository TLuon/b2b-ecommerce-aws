import React, { useCallback, useEffect, useState } from 'react';
import {
  Award,
  ChevronLeft,
  ChevronRight,
  Copy,
  CreditCard,
  PlusCircle,
  RefreshCw,
  Wallet,
  X,
} from 'lucide-react';
import { formatEpoch } from '../../components/layout/StatusBadge';
import { Button } from '../../components/ui/Button';
import { StatusBadge, formatVnd } from '../../components/ui/StatusBadge';
import { PaginationMeta, VietQRPayload, ecosystemApi } from '../../services/ecosystemApi';
import { apiRequest } from '../../services/httpClient';
import { useAuthStore } from '../../stores/authStore';
import { useWalletStore } from '../../stores/walletStore';

interface WalletFullData {
  companyId: string;
  balance: number;
  rewardPoints: number;
  membershipTier: string;
  tierDiscountPct: number;
  version: number;
  creditSummary?: {
    creditLimit: number;
    lockedCredit: number;
    usedCredit: number;
    availableCredit: number;
  };
  transactions: Array<Record<string, unknown>>;
  pagination?: PaginationMeta;
}

export const WalletPage: React.FC = () => {
  const { authUser } = useAuthStore();
  const { fetchWallet: refreshGlobalWallet } = useWalletStore();

  const [data, setData] = useState<WalletFullData | null>(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [banner, setBanner] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Top-up modal state
  const [topupOpen, setTopupOpen] = useState(false);
  const [topupAmount, setTopupAmount] = useState(2_000_000);
  const [topupSession, setTopupSession] = useState<{
    topupId: string;
    amount: number;
    vietqr: VietQRPayload;
  } | null>(null);
  const [topupLoading, setTopupLoading] = useState(false);

  // Repay Net-30 modal state
  const [repayOpen, setRepayOpen] = useState(false);
  const [repayMethod, setRepayMethod] = useState<'WALLET' | 'VIETQR'>('WALLET');
  const [repayAmount, setRepayAmount] = useState(0);
  const [repaySession, setRepaySession] = useState<{
    repayId: string;
    amount: number;
    vietqr: VietQRPayload;
  } | null>(null);
  const [repayLoading, setRepayLoading] = useState(false);

  const loadWallet = useCallback(async () => {
    if (!authUser || authUser.role === 'SHOP_OWNER' || authUser.role === 'PLATFORM_ADMIN') return;
    setLoading(true);
    try {
      const res = await apiRequest<WalletFullData>(
        `/api/v1/wallet/balance?page=${page}&pageSize=10`,
      );
      setData(res);
      refreshGlobalWallet();
    } catch (e) {
      setBanner({ type: 'err', text: e instanceof Error ? e.message : 'Lỗi tải dữ liệu Ví.' });
    } finally {
      setLoading(false);
    }
  }, [authUser, page, refreshGlobalWallet]);

  useEffect(() => {
    loadWallet();
  }, [loadWallet]);

  const handleInitTopup = async (e: React.FormEvent) => {
    e.preventDefault();
    setTopupLoading(true);
    try {
      const res = await ecosystemApi.walletTopupInit(topupAmount);
      setTopupSession({ topupId: res.topupId, amount: res.amount, vietqr: res.vietqr });
    } catch (err) {
      setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Không thể tạo QR nạp tiền.' });
    } finally {
      setTopupLoading(false);
    }
  };

  const handleConfirmTopup = async () => {
    if (!topupSession) return;
    setTopupLoading(true);
    try {
      const res = await ecosystemApi.walletTopupConfirm(topupSession.topupId);
      setBanner({
        type: 'ok',
        text: `Nạp thành công ${formatVnd(res.amount)} vào Ví! Số dư mới: ${formatVnd(res.newBalance)}.`,
      });
      setTopupSession(null);
      setTopupOpen(false);
      loadWallet();
    } catch (err) {
      setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Xác nhận nạp tiền thất bại.' });
    } finally {
      setTopupLoading(false);
    }
  };

  const handleSubmitRepay = async (e: React.FormEvent) => {
    e.preventDefault();
    setRepayLoading(true);
    try {
      if (repayMethod === 'WALLET') {
        const res = await ecosystemApi.repayCredit({
          paymentMethod: 'WALLET',
          amount: repayAmount,
        });
        setBanner({
          type: 'ok',
          text: `Đã thanh toán ${formatVnd(res.repaidAmount)} công nợ Net-30 bằng Ví. Hạn mức khả dụng: ${formatVnd(res.availableCredit)}.`,
        });
        setRepayOpen(false);
        loadWallet();
      } else if (!repaySession) {
        const initRes = await ecosystemApi.repayCreditInit(repayAmount);
        setRepaySession({
          repayId: initRes.repayId,
          amount: initRes.amount,
          vietqr: initRes.vietqr,
        });
      }
    } catch (err) {
      setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Thanh toán công nợ thất bại.' });
    } finally {
      setRepayLoading(false);
    }
  };

  const handleConfirmRepayQr = async () => {
    if (!repaySession) return;
    setRepayLoading(true);
    try {
      const res = await ecosystemApi.repayCredit({
        paymentMethod: 'VIETQR',
        repayId: repaySession.repayId,
      });
      setBanner({
        type: 'ok',
        text: `Đã thanh toán ${formatVnd(res.repaidAmount)} công nợ Net-30 qua VietQR! Hạn mức khả dụng: ${formatVnd(res.availableCredit)}.`,
      });
      setRepaySession(null);
      setRepayOpen(false);
      loadWallet();
    } catch (err) {
      setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Xác nhận trả nợ VietQR thất bại.' });
    } finally {
      setRepayLoading(false);
    }
  };

  const credit = data?.creditSummary || {
    creditLimit: 0,
    lockedCredit: 0,
    usedCredit: 0,
    availableCredit: 0,
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold text-slate-900">
            Ví B2B OfficeHub, Điểm Thưởng & Công nợ Net-30
          </h1>
          <p className="text-xs text-slate-500">
            Nạp tiền nhanh qua VietQR Vietcombank (9344566957 — TRAN THANH LUON) & quản lý hạn mức tín dụng.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            size="sm"
            leftIcon={<PlusCircle className="h-3.5 w-3.5" />}
            onClick={() => {
              setTopupSession(null);
              setTopupOpen(true);
            }}
          >
            Nạp tiền vào Ví
          </Button>
          {credit.usedCredit > 0 && (
            <Button
              variant="secondary-outline"
              size="sm"
              leftIcon={<CreditCard className="h-3.5 w-3.5" />}
              onClick={() => {
                setRepaySession(null);
                setRepayAmount(credit.usedCredit);
                setRepayOpen(true);
              }}
            >
              Trả nợ Net-30 ({formatVnd(credit.usedCredit)})
            </Button>
          )}
          <Button
            variant="ghost"
            size="sm"
            loading={loading}
            onClick={loadWallet}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Làm mới
          </Button>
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
          <button type="button" onClick={() => setBanner(null)}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {data && (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="rounded-xl bg-gradient-to-br from-emerald-600 to-teal-700 p-5 text-white shadow">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-emerald-100">Số dư Ví khả dụng</span>
                <Wallet className="h-5 w-5 text-emerald-200" />
              </div>
              <p className="mt-2 text-2xl font-extrabold tabular-nums">{formatVnd(data.balance)}</p>
              <p className="mt-1 text-xs text-emerald-100">
                Công ty: {data.companyId} · Optimistic Lock v{data.version}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500">Hạng Thành Viên & Điểm</span>
                <Award className="h-5 w-5 text-amber-500" />
              </div>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="text-2xl font-extrabold text-slate-900">{data.membershipTier}</span>
                <span className="text-xs font-semibold text-orange-600">
                  (Giảm {Number(data.tierDiscountPct || 0).toFixed(1).replace(/\.0$/, '')}% ưu đãi)
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-500 tabular-nums">
                Điểm tích lũy: <strong>{data.rewardPoints.toLocaleString('vi-VN')}</strong> điểm
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500">Công nợ Net-30</span>
                <CreditCard className="h-5 w-5 text-blue-600" />
              </div>
              <p className="mt-2 text-2xl font-extrabold text-slate-900 tabular-nums">
                {formatVnd(credit.availableCredit)}
              </p>
              <p className="mt-1 text-xs text-slate-500 tabular-nums">
                Hạn mức: {formatVnd(credit.creditLimit)} · Đang nợ:{' '}
                <strong className="text-rose-600">{formatVnd(credit.usedCredit)}</strong>
              </p>
            </div>
          </div>

          {/* Transaction Ledger */}
          <div className="rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="border-b border-slate-100 px-4 py-3 text-sm font-bold text-slate-900">
              Lịch sử giao dịch Ví B2B
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Mã GD</th>
                    <th className="px-4 py-3">Loại</th>
                    <th className="px-4 py-3">Mã tham chiếu</th>
                    <th className="px-4 py-3 text-right">Số tiền</th>
                    <th className="px-4 py-3 text-right">Số dư sau GD</th>
                    <th className="px-4 py-3">Ghi chú</th>
                    <th className="px-4 py-3">Thời gian</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.transactions.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-6 text-center text-slate-400">
                        Chưa có giao dịch Ví nào.
                      </td>
                    </tr>
                  ) : (
                    data.transactions.map((t) => {
                      const txnType = String(t.txn_type || '');
                      const isCredit = txnType === 'TOPUP' || txnType === 'REFUND';
                      return (
                        <tr key={String(t.txn_id)} className="hover:bg-slate-50/60">
                          <td className="px-4 py-3 font-semibold text-slate-800">{String(t.txn_id)}</td>
                          <td className="px-4 py-3">
                            <StatusBadge status={txnType} />
                          </td>
                          <td className="px-4 py-3 text-slate-600">{String(t.order_id || '—')}</td>
                          <td
                            className={`px-4 py-3 text-right font-bold tabular-nums ${
                              isCredit ? 'text-emerald-600' : 'text-rose-600'
                            }`}
                          >
                            {isCredit ? '+' : '-'}
                            {formatVnd(Number(t.amount || 0))}
                          </td>
                          <td className="px-4 py-3 text-right font-semibold tabular-nums">
                            {formatVnd(Number(t.balance_after || 0))}
                          </td>
                          <td className="px-4 py-3 text-slate-600">{String(t.note || '')}</td>
                          <td className="px-4 py-3 text-slate-500">
                            {formatEpoch(Number(t.created_at || 0))}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {data.pagination && (
              <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
                <span>
                  Tổng {data.pagination.totalItems} giao dịch — Trang {data.pagination.page}/
                  {Math.max(1, data.pagination.totalPages)}
                </span>
                <div className="flex items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={!data.pagination.hasPrev}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
                  >
                    Trước
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={!data.pagination.hasNext}
                    onClick={() => setPage((p) => p + 1)}
                    leftIcon={<ChevronRight className="h-3.5 w-3.5" />}
                  >
                    Sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        </>
      )}

      {/* Modal: Wallet Top-up via VietQR */}
      {topupOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900">Nạp tiền vào Ví B2B qua VietQR</h3>
              <button type="button" onClick={() => setTopupOpen(false)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>

            {!topupSession ? (
              <form onSubmit={handleInitTopup} className="mt-4 space-y-4">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Số tiền muốn nạp (tối thiểu 10.000đ)
                  </label>
                  <input
                    type="number"
                    min={10000}
                    step={10000}
                    value={topupAmount}
                    onChange={(e) => setTopupAmount(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-bold text-orange-600 focus:border-orange-500 focus:outline-none"
                  />
                </div>
                <div className="flex flex-wrap gap-2">
                  {[1_000_000, 2_000_000, 5_000_000, 10_000_000].map((v) => (
                    <button
                      key={v}
                      type="button"
                      onClick={() => setTopupAmount(v)}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold hover:border-orange-400 hover:bg-orange-50"
                    >
                      {formatVnd(v)}
                    </button>
                  ))}
                </div>
                <div className="flex justify-end gap-2">
                  <Button type="button" variant="ghost" onClick={() => setTopupOpen(false)}>
                    Hủy
                  </Button>
                  <Button type="submit" variant="primary" loading={topupLoading}>
                    Tạo mã QR Vietcombank
                  </Button>
                </div>
              </form>
            ) : (
              <div className="mt-4 space-y-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 items-center">
                  <img
                    src={topupSession.vietqr.vietqrUrl}
                    alt="VietQR Topup"
                    className="mx-auto w-48 rounded-xl border border-slate-200 p-1"
                  />
                  <div className="space-y-1.5 text-xs">
                    <div className="font-bold text-slate-900">Vietcombank</div>
                    <div className="flex items-center gap-1.5 font-bold text-blue-700">
                      <span>{topupSession.vietqr.accountNo}</span>
                      <button
                        type="button"
                        onClick={() => navigator.clipboard?.writeText(topupSession.vietqr.accountNo)}
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <div className="font-bold text-slate-900">{topupSession.vietqr.accountName}</div>
                    <div className="text-base font-extrabold text-orange-600 tabular-nums">
                      {formatVnd(topupSession.amount)}
                    </div>
                    <div className="rounded bg-slate-100 px-2 py-1 font-mono text-[11px]">
                      {topupSession.vietqr.memo}
                    </div>
                  </div>
                </div>
                <div className="flex justify-end gap-2">
                  <Button variant="ghost" onClick={() => setTopupOpen(false)}>
                    Đóng
                  </Button>
                  <Button variant="success" loading={topupLoading} onClick={handleConfirmTopup}>
                    Tôi đã chuyển khoản (Xác nhận)
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Modal: Net-30 Credit Repayment */}
      {repayOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900">Thanh toán Công nợ Net-30</h3>
              <button type="button" onClick={() => setRepayOpen(false)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>

            {!repaySession ? (
              <form onSubmit={handleSubmitRepay} className="mt-4 space-y-4">
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <button
                    type="button"
                    onClick={() => setRepayMethod('WALLET')}
                    className={`rounded-xl border p-3 text-left font-semibold ${
                      repayMethod === 'WALLET'
                        ? 'border-orange-600 bg-orange-50 text-orange-700'
                        : 'border-slate-200 text-slate-700'
                    }`}
                  >
                    Trả bằng Ví OfficeHub
                  </button>
                  <button
                    type="button"
                    onClick={() => setRepayMethod('VIETQR')}
                    className={`rounded-xl border p-3 text-left font-semibold ${
                      repayMethod === 'VIETQR'
                        ? 'border-blue-600 bg-blue-50 text-blue-700'
                        : 'border-slate-200 text-slate-700'
                    }`}
                  >
                    Chuyển khoản VietQR
                  </button>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Số tiền thanh toán (tối đa {formatVnd(credit.usedCredit)})
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={credit.usedCredit}
                    value={repayAmount}
                    onChange={(e) => setRepayAmount(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-bold text-orange-600 focus:border-orange-500 focus:outline-none"
                  />
                </div>

                <div className="flex justify-end gap-2">
                  <Button type="button" variant="ghost" onClick={() => setRepayOpen(false)}>
                    Hủy
                  </Button>
                  <Button type="submit" variant="primary" loading={repayLoading}>
                    {repayMethod === 'WALLET' ? 'Thanh toán ngay' : 'Tạo QR trả nợ'}
                  </Button>
                </div>
              </form>
            ) : (
              <div className="mt-4 space-y-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 items-center">
                  <img
                    src={repaySession.vietqr.vietqrUrl}
                    alt="VietQR Repay"
                    className="mx-auto w-48 rounded-xl border border-slate-200 p-1"
                  />
                  <div className="space-y-1.5 text-xs">
                    <div className="font-bold text-slate-900">Vietcombank</div>
                    <div className="font-bold text-blue-700">{repaySession.vietqr.accountNo}</div>
                    <div className="font-bold text-slate-900">{repaySession.vietqr.accountName}</div>
                    <div className="text-base font-extrabold text-orange-600 tabular-nums">
                      {formatVnd(repaySession.amount)}
                    </div>
                    <div className="rounded bg-slate-100 px-2 py-1 font-mono text-[11px]">
                      {repaySession.vietqr.memo}
                    </div>
                  </div>
                </div>
                <div className="flex justify-end gap-2">
                  <Button variant="ghost" onClick={() => setRepayOpen(false)}>
                    Đóng
                  </Button>
                  <Button variant="success" loading={repayLoading} onClick={handleConfirmRepayQr}>
                    Tôi đã chuyển khoản (Xác nhận)
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
