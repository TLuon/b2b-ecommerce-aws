import React, { useEffect } from 'react';
import { Award, RefreshCw, Wallet } from 'lucide-react';
import { formatEpoch, formatVnd, StatusBadge } from '../../components/layout/StatusBadge';
import { useAuthStore } from '../../stores/authStore';
import { useWalletStore } from '../../stores/walletStore';

export const WalletPage: React.FC = () => {
  const activeUser = useAuthStore((s) => s.activeUser);
  const { wallet, loading, error, fetchWallet } = useWalletStore();

  useEffect(() => {
    if (activeUser && activeUser.role !== 'SHOP_OWNER' && activeUser.role !== 'PLATFORM_ADMIN') {
      fetchWallet();
    }
  }, [activeUser?.user_id, activeUser?.role, fetchWallet]);

  if (activeUser?.role === 'SHOP_OWNER' || activeUser?.role === 'PLATFORM_ADMIN') {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
        Ví OfficeHub chỉ áp dụng cho tài khoản Doanh nghiệp mua hàng (Buyer). Hãy chuyển vai trò qua{' '}
        <strong>RoleSwitcher</strong> sang <code>u-sv-req</code> hoặc <code>u-bm-req</code> để xem ví.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Ví Điện Tử Sàn OfficeHub & Điểm Thưởng</h1>
          <p className="text-xs text-slate-500">
            Thanh toán đơn hàng tức thì, nhận hoàn tiền khiếu nại & tích điểm thăng hạng thành viên
          </p>
        </div>
        <button
          type="button"
          onClick={() => fetchWallet()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Làm mới số dư
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">{error}</div>
      )}

      {wallet && (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="rounded-xl bg-gradient-to-br from-emerald-600 to-teal-700 p-5 text-white shadow">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-emerald-100">Số dư khả dụng</span>
                <Wallet className="h-5 w-5 text-emerald-200" />
              </div>
              <p className="mt-2 text-2xl font-extrabold">{formatVnd(wallet.balance)}</p>
              <p className="mt-1 text-xs text-emerald-100">
                Công ty: {wallet.companyId} · Optimistic Lock v{wallet.version}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">Hạng thành viên B2B</span>
                <Award className="h-5 w-5 text-amber-500" />
              </div>
              <div className="mt-2 flex items-center gap-2">
                <StatusBadge status={wallet.membershipTier} />
                <span className="text-sm font-bold text-slate-900">
                  Ưu đãi tự động {wallet.tierDiscountPct}%
                </span>
              </div>
              <p className="mt-2 text-xs text-slate-500">
                Mốc hạng: SILVER (300đ) · GOLD (1.000đ) · PLATINUM (5.000đ)
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <span className="text-xs font-medium text-slate-500">Điểm tích lũy (Loyalty Points)</span>
              <p className="mt-2 text-2xl font-extrabold text-indigo-600">
                {wallet.rewardPoints.toLocaleString('vi-VN')} điểm
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Tự động cộng qua EventBridge khi đơn hàng chuyển CONFIRMED (1 điểm / 100.000đ)
              </p>
            </div>
          </div>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-bold text-slate-900">Lịch Sử Biến Động Số Dư Ví</h2>
            {wallet.transactions.length === 0 ? (
              <p className="py-8 text-center text-xs text-slate-400">
                Chưa có giao dịch trừ ví hoặc hoàn tiền phát sinh.
              </p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                    <tr>
                      <th className="px-3 py-2">Mã GD</th>
                      <th className="px-3 py-2">Loại</th>
                      <th className="px-3 py-2">Đơn hàng</th>
                      <th className="px-3 py-2">Nội dung</th>
                      <th className="px-3 py-2 text-right">Biến động</th>
                      <th className="px-3 py-2 text-right">Số dư sau GD</th>
                      <th className="px-3 py-2">Thời gian</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {wallet.transactions.map((t) => (
                      <tr key={t.txn_id}>
                        <td className="px-3 py-2 font-mono">{t.txn_id}</td>
                        <td className="px-3 py-2">
                          <StatusBadge status={t.txn_type === 'REFUND' ? 'RESOLVED' : 'OPEN'} />
                        </td>
                        <td className="px-3 py-2 font-mono">{t.order_id}</td>
                        <td className="px-3 py-2">{t.note}</td>
                        <td
                          className={`px-3 py-2 text-right font-bold ${
                            t.amount >= 0 ? 'text-emerald-600' : 'text-rose-600'
                          }`}
                        >
                          {t.amount >= 0 ? `+${formatVnd(t.amount)}` : formatVnd(t.amount)}
                        </td>
                        <td className="px-3 py-2 text-right font-semibold">{formatVnd(t.balance_after)}</td>
                        <td className="px-3 py-2 text-slate-500">{formatEpoch(t.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
};
