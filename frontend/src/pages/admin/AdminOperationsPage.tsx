import React, { useEffect, useState } from 'react';
import { Building2, Check, DollarSign, Download, ShieldAlert, Store, X } from 'lucide-react';
import { formatVnd, StatusBadge } from '../../components/layout/StatusBadge';
import {
  ecosystemApi,
  SettlementItem,
  SupportTicketItem,
} from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';
import { exportToCsv } from '../../utils/csvExport';

export const AdminOperationsPage: React.FC = () => {
  const activeUser = useAuthStore((s) => s.activeUser);
  const [companies, setCompanies] = useState<
    Array<{
      company_id: string;
      company_name: string;
      tax_code: string;
      kyb_status: string;
      credit_limit: number;
      used_credit: number;
      locked_credit: number;
      payment_terms: string;
    }>
  >([]);
  const [shops, setShops] = useState<
    Array<{
      shop_id: string;
      shop_name: string;
      tax_code: string;
      commission_rate: number;
      status: string;
      category: string;
    }>
  >([]);
  const [settlements, setSettlements] = useState<SettlementItem[]>([]);
  const [summary, setSummary] = useState({
    totalGross: 0,
    totalCommission: 0,
    totalDisputeDeduction: 0,
    totalNetPayout: 0,
  });
  const [tickets, setTickets] = useState<SupportTicketItem[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const loadAll = async () => {
    try {
      const [cRes, sRes, stRes, tRes] = await Promise.all([
        ecosystemApi.adminListCompanies(),
        ecosystemApi.adminListShops(),
        ecosystemApi.adminListSettlements(),
        ecosystemApi.getSupportTickets(),
      ]);
      setCompanies(cRes.companies);
      setShops(sRes.shops);
      setSettlements(stRes.settlements);
      setSummary(stRes.summary);
      setTickets(tRes.tickets);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Không tải được dữ liệu quản trị');
    }
  };

  useEffect(() => {
    if (activeUser?.role === 'PLATFORM_ADMIN') {
      loadAll();
    }
  }, [activeUser?.user_id, activeUser?.role]);

  if (activeUser?.role !== 'PLATFORM_ADMIN') {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
        Trang này yêu cầu quyền <code>PLATFORM_ADMIN</code>. Hãy chuyển sang <code>u-platform</code> trên{' '}
        <strong>RoleSwitcher</strong>.
      </div>
    );
  }

  const runAction = async (fn: () => Promise<{ message: string }>) => {
    setMsg(null);
    setErr(null);
    try {
      const res = await fn();
      setMsg(res.message);
      await loadAll();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Thao tác thất bại');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          Quản Trị Sàn — KYB, Cửa Hàng, Đối Soát 5% & Trọng Tài Khiếu Nại
        </h1>
        <p className="text-xs text-slate-500">
          Quyền điều hành toàn sàn OfficeHub B2B (Maker-Checker & Tài chính minh bạch)
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          {msg}
        </div>
      )}
      {err && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-800">
          {err}
        </div>
      )}

      {/* 1. KYB & Credit Management */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm text-xs">
        <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <Building2 className="h-4 w-4 text-indigo-600" />
          1. Hồ Sơ Pháp Lý KYB & Hạn Mức Công Nợ Net-30
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Mã DN</th>
                <th className="px-3 py-2">Tên Doanh Nghiệp (MST)</th>
                <th className="px-3 py-2">KYB</th>
                <th className="px-3 py-2 text-right">Hạn mức Net-30</th>
                <th className="px-3 py-2 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {companies.map((c) => (
                <tr key={c.company_id}>
                  <td className="px-3 py-2 font-mono font-bold">{c.company_id}</td>
                  <td className="px-3 py-2">
                    {c.company_name} <span className="text-slate-400">({c.tax_code})</span>
                  </td>
                  <td className="px-3 py-2">
                    <StatusBadge status={c.kyb_status} />
                  </td>
                  <td className="px-3 py-2 text-right font-semibold">{formatVnd(c.credit_limit)}</td>
                  <td className="px-3 py-2 text-right">
                    {c.kyb_status !== 'VERIFIED' ? (
                      <button
                        type="button"
                        onClick={() =>
                          runAction(() =>
                            ecosystemApi.adminUpdateCompanyCredit(c.company_id, {
                              kybStatus: 'VERIFIED',
                              creditLimit: 50_000_000,
                              paymentTerms: 'NET_30',
                            }),
                          )
                        }
                        className="rounded bg-emerald-600 px-2.5 py-1 font-semibold text-white hover:bg-emerald-700"
                      >
                        Duyệt KYB + Cấp 50tr
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() =>
                          runAction(() =>
                            ecosystemApi.adminUpdateCompanyCredit(c.company_id, {
                              creditLimit: c.credit_limit + 50_000_000,
                            }),
                          )
                        }
                        className="rounded border border-slate-300 px-2.5 py-1 font-semibold hover:bg-slate-50"
                      >
                        +50tr Hạn Mức
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 2. Shop Management */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm text-xs">
        <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <Store className="h-4 w-4 text-orange-600" />
          2. Quản Lý Cửa Hàng & Hoa Hồng Sàn (FR-10, FR-11)
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Shop ID</th>
                <th className="px-3 py-2">Tên Gian Hàng</th>
                <th className="px-3 py-2 text-center">Hoa hồng</th>
                <th className="px-3 py-2">Trạng thái</th>
                <th className="px-3 py-2 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shops.map((s) => (
                <tr key={s.shop_id}>
                  <td className="px-3 py-2 font-mono font-bold">{s.shop_id}</td>
                  <td className="px-3 py-2">{s.shop_name}</td>
                  <td className="px-3 py-2 text-center font-semibold">{(s.commission_rate * 100).toFixed(1)}%</td>
                  <td className="px-3 py-2">
                    <StatusBadge status={s.status} />
                  </td>
                  <td className="px-3 py-2 text-right">
                    <button
                      type="button"
                      onClick={() =>
                        runAction(() =>
                          ecosystemApi.adminUpdateShop(s.shop_id, {
                            status: s.status === 'ACTIVE' ? 'SUSPENDED' : 'ACTIVE',
                          }),
                        )
                      }
                      className={`rounded px-2.5 py-1 font-semibold text-white ${
                        s.status === 'ACTIVE'
                          ? 'bg-rose-600 hover:bg-rose-700'
                          : 'bg-emerald-600 hover:bg-emerald-700'
                      }`}
                    >
                      {s.status === 'ACTIVE' ? 'Đình chỉ (SUSPEND)' : 'Kích hoạt (ACTIVE)'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 3. Settlements & Payout */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <DollarSign className="h-4 w-4 text-emerald-600" />
            3. Bảng Đối Soát Doanh Thu & Giải Ngân Shop
          </h2>
          <div className="flex flex-wrap items-center gap-3 text-xs font-semibold">
            <span>Tổng Gross: {formatVnd(summary.totalGross)}</span>
            <span className="text-indigo-700">Hoa hồng sàn: {formatVnd(summary.totalCommission)}</span>
            <span className="text-rose-600">Trừ khiếu nại: {formatVnd(summary.totalDisputeDeduction)}</span>
            <span className="text-emerald-700">Thực chi Shop: {formatVnd(summary.totalNetPayout)}</span>
            <button
              type="button"
              onClick={() =>
                exportToCsv(
                  'doi-soat-payout-toan-san.csv',
                  ['Ma doi soat', 'Shop', 'Ma don', 'Gross', 'Hoa hong', 'Tru boi thuong', 'Thuc nhan', 'Trang thai'],
                  settlements.map((st) => [
                    st.settlement_id,
                    st.shop_id,
                    st.order_id,
                    st.gross_amount,
                    st.commission_amount,
                    st.dispute_deduction,
                    st.net_payout,
                    st.status,
                  ]),
                )
              }
              className="inline-flex items-center gap-1 rounded-lg border border-orange-300 bg-orange-50 px-2.5 py-1 text-orange-700 hover:bg-orange-100"
            >
              <Download className="h-3.5 w-3.5" /> Xuất CSV
            </button>
          </div>
        </div>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Mã Đối Soát</th>
                <th className="px-3 py-2">Shop / Đơn</th>
                <th className="px-3 py-2 text-right">Gross</th>
                <th className="px-3 py-2 text-right">Hoa hồng</th>
                <th className="px-3 py-2 text-right">Trừ bồi thường</th>
                <th className="px-3 py-2 text-right">Thực nhận</th>
                <th className="px-3 py-2">Trạng thái</th>
                <th className="px-3 py-2 text-right">Giải ngân</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {settlements.map((st) => (
                <tr key={st.settlement_id}>
                  <td className="px-3 py-2 font-mono">{st.settlement_id}</td>
                  <td className="px-3 py-2">
                    {st.shop_id} <span className="block text-slate-400">{st.order_id}</span>
                  </td>
                  <td className="px-3 py-2 text-right">{formatVnd(st.gross_amount)}</td>
                  <td className="px-3 py-2 text-right text-indigo-700">-{formatVnd(st.commission_amount)}</td>
                  <td className="px-3 py-2 text-right text-rose-600">-{formatVnd(st.dispute_deduction)}</td>
                  <td className="px-3 py-2 text-right font-bold text-emerald-700">{formatVnd(st.net_payout)}</td>
                  <td className="px-3 py-2">
                    <StatusBadge status={st.status} />
                  </td>
                  <td className="px-3 py-2 text-right">
                    {st.status === 'READY' ? (
                      <button
                        type="button"
                        onClick={() => runAction(() => ecosystemApi.adminPayoutSettlement(st.settlement_id))}
                        className="rounded bg-emerald-600 px-2.5 py-1 font-semibold text-white hover:bg-emerald-700"
                      >
                        Giải Ngân Ngay
                      </button>
                    ) : (
                      <span className="font-mono text-[11px] text-slate-400">{st.payout_reference || '—'}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 4. Dispute Arbitration (Maker-Checker) */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm text-xs">
        <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <ShieldAlert className="h-4 w-4 text-rose-600" />
          4. Trọng Tài Phân Xử Khiếu Nại (Hoàn Tiền Tức Thì Vào Ví Sàn)
        </h2>
        <div className="mt-3 space-y-2">
          {tickets.map((t) => (
            <div key={t.ticket_id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono font-bold">{t.ticket_id}</span>
                  <StatusBadge status={t.status} />
                  <span className="text-slate-500">
                    {t.company_id} vs {t.shop_id} · Yêu cầu: <strong>{formatVnd(t.requested_refund_amount)}</strong>
                  </span>
                </div>
                <p className="mt-1 text-slate-700">{t.description}</p>
                {t.shop_response && <p className="text-sky-700">Giải trình Shop: {t.shop_response}</p>}
              </div>
              {t.status !== 'RESOLVED' && t.status !== 'REJECTED' && (
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      runAction(() =>
                        ecosystemApi.adminResolveTicket(t.ticket_id, {
                          decision: 'APPROVE_REFUND',
                          approvedRefundAmount: t.requested_refund_amount || 500_000,
                          adminNote: 'Admin duyệt bồi thường hoàn tiền tức thì vào Ví OfficeHub.',
                        }),
                      )
                    }
                    className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-700"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Duyệt Hoàn {formatVnd(t.requested_refund_amount || 500_000)}
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      runAction(() =>
                        ecosystemApi.adminResolveTicket(t.ticket_id, {
                          decision: 'REJECT',
                          approvedRefundAmount: 0,
                          adminNote: 'Không đủ căn cứ bồi thường.',
                        }),
                      )
                    }
                    className="inline-flex items-center gap-1 rounded bg-slate-700 px-3 py-1.5 font-semibold text-white hover:bg-slate-800"
                  >
                    <X className="h-3.5 w-3.5" />
                    Từ Chối
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
