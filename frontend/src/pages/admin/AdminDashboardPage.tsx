import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  BadgeCheck,
  CheckSquare,
  DollarSign,
  ReceiptText,
  Scale,
  Store,
  Wallet,
} from 'lucide-react';
import { formatVnd } from '../../components/ui/StatusBadge';
import { AdminDashboardSummary, ecosystemApi } from '../../services/ecosystemApi';

export const AdminDashboardPage: React.FC = () => {
  const [summary, setSummary] = useState<AdminDashboardSummary | null>(null);

  useEffect(() => {
    ecosystemApi
      .adminDashboardSummary()
      .then(setSummary)
      .catch(() => {});
  }, []);

  const actionCards = [
    {
      to: '/admin/kyb',
      title: 'Doanh nghiệp chờ duyệt KYB',
      count: summary?.pendingKybCount ?? 0,
      icon: BadgeCheck,
      tone: 'text-amber-600 bg-amber-50 border-amber-200',
    },
    {
      to: '/admin/shops',
      title: 'Shop mới chờ duyệt mở',
      count: summary?.pendingShopsCount ?? 0,
      icon: Store,
      tone: 'text-blue-600 bg-blue-50 border-blue-200',
    },
    {
      to: '/admin/product-approvals',
      title: 'Sản phẩm chờ kiểm duyệt',
      count: summary?.pendingProductsCount ?? 0,
      icon: CheckSquare,
      tone: 'text-orange-600 bg-orange-50 border-orange-200',
    },
    {
      to: '/admin/disputes',
      title: 'Khiếu nại RMA đang mở',
      count: summary?.openDisputesCount ?? 0,
      icon: Scale,
      tone: 'text-rose-600 bg-rose-50 border-rose-200',
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-extrabold text-slate-900">
          Dashboard Điều hành Toàn sàn OfficeHub B2B
        </h1>
        <p className="text-xs text-slate-500">
          Tổng quan doanh thu toàn sàn, hoa hồng 5–6% và hàng chờ kiểm duyệt theo thời gian thực.
        </p>
      </div>

      {/* Top Financial KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl bg-slate-900 p-5 text-white shadow">
          <div className="flex items-center justify-between text-xs text-slate-300">
            <span>Tổng GMV Toàn Sàn</span>
            <DollarSign className="h-4 w-4 text-orange-400" />
          </div>
          <p className="mt-2 text-2xl font-extrabold tabular-nums">
            {formatVnd(summary?.totalGmv ?? 0)}
          </p>
          <p className="mt-1 text-[11px] text-slate-400">
            Đơn xác nhận: {summary?.confirmedOrders ?? 0} / {summary?.totalOrders ?? 0} đơn
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Doanh thu Hoa hồng Sàn</span>
            <ReceiptText className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-extrabold text-emerald-600 tabular-nums">
            {formatVnd(summary?.totalCommission ?? 0)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">Phí sàn 5%–6% trên đơn hoàn tất</p>
        </div>

        <Link
          to="/admin/settlements"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs hover:border-orange-300"
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Đối soát chờ Payout</span>
            <Wallet className="h-4 w-4 text-blue-600" />
          </div>
          <p className="mt-2 text-2xl font-extrabold text-blue-700 tabular-nums">
            {formatVnd(summary?.pendingPayoutAmount ?? 0)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            {summary?.pendingPayoutCount ?? 0} khoản chờ giải ngân cho Shop →
          </p>
        </Link>

        <Link
          to="/admin/cloud-ops"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs hover:border-orange-300"
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Cloud Ops & Saga</span>
            <Activity className="h-4 w-4 text-orange-600" />
          </div>
          <p className="mt-2 text-lg font-extrabold text-slate-900">Athena & Chaos</p>
          <p className="mt-1 text-[11px] text-orange-600 font-semibold">
            Mở bảng điều khiển Cloud Ops →
          </p>
        </Link>
      </div>

      {/* Pending Review Queue Cards */}
      <div>
        <h2 className="mb-3 text-sm font-bold text-slate-900">Hàng chờ Kiểm duyệt & Xử lý</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {actionCards.map((card) => {
            const Icon = card.icon;
            return (
              <Link
                key={card.to}
                to={card.to}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition hover:border-orange-400"
              >
                <div>
                  <div className="text-xs font-medium text-slate-500">{card.title}</div>
                  <div className="mt-1 text-2xl font-extrabold text-slate-900 tabular-nums">
                    {card.count}
                  </div>
                </div>
                <div className={`rounded-xl border p-2.5 ${card.tone}`}>
                  <Icon className="h-5 w-5" />
                </div>
              </Link>
            );
          })}
        </div>
      </div>
    </div>
  );
};
