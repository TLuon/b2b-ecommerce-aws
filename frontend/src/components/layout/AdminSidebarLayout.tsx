import React, { useEffect, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  BadgeCheck,
  CheckSquare,
  LayoutDashboard,
  LogOut,
  ReceiptText,
  Scale,
  ShieldCheck,
  Store,
  Wallet,
} from 'lucide-react';
import { AdminDashboardSummary, ecosystemApi } from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';

export const AdminSidebarLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const navigate = useNavigate();
  const { authUser, logout } = useAuthStore();
  const [summary, setSummary] = useState<AdminDashboardSummary | null>(null);

  useEffect(() => {
    ecosystemApi
      .adminDashboardSummary()
      .then(setSummary)
      .catch(() => {});
  }, []);

  const menuItems = [
    { to: '/admin/dashboard', label: 'Dashboard Toàn Sàn', icon: LayoutDashboard },
    {
      to: '/admin/kyb',
      label: 'Duyệt Doanh Nghiệp KYB',
      icon: BadgeCheck,
      badge: summary?.pendingKybCount,
    },
    {
      to: '/admin/shops',
      label: 'Duyệt & Quản Lý Shop',
      icon: Store,
      badge: summary?.pendingShopsCount,
    },
    {
      to: '/admin/product-approvals',
      label: 'Kiểm Duyệt Sản Phẩm',
      icon: CheckSquare,
      badge: summary?.pendingProductsCount,
    },
    { to: '/admin/orders', label: 'Đơn Hàng & Hóa Đơn', icon: ReceiptText },
    {
      to: '/admin/disputes',
      label: 'Trọng Tài Tranh Chấp',
      icon: Scale,
      badge: summary?.openDisputesCount,
    },
    {
      to: '/admin/settlements',
      label: 'Đối Soát & Payout Shop',
      icon: Wallet,
      badge: summary?.pendingPayoutCount,
    },
    { to: '/admin/cloud-ops', label: 'Cloud Ops, Saga & Athena', icon: Activity },
  ];

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Enterprise Navy Sidebar */}
      <aside className="flex w-64 shrink-0 flex-col bg-slate-900 text-slate-200">
        <div className="border-b border-slate-800 p-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-orange-600 text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-white">OfficeHub Admin</div>
              <div className="text-[11px] text-slate-400">Quản Trị Toàn Sàn B2B</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3 text-xs">
          {menuItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center justify-between rounded-lg px-3 py-2.5 font-medium transition ${
                    isActive
                      ? 'bg-orange-600 text-white font-semibold shadow-sm'
                      : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                  }`
                }
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.badge ? (
                  <span className="rounded-full bg-amber-500 px-1.5 py-0.5 text-[10px] font-bold text-slate-950">
                    {item.badge}
                  </span>
                ) : null}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-3 space-y-2 text-xs">
          <Link
            to="/"
            className="block rounded-lg border border-slate-700 px-3 py-2 text-center font-medium text-slate-300 hover:bg-slate-800"
          >
            Xem Trang Sàn →
          </Link>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate('/login');
            }}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-800 px-3 py-2 font-semibold text-slate-200 hover:bg-rose-600 hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" /> Đăng xuất
          </button>
        </div>
      </aside>

      <div className="flex flex-1 flex-col min-w-0">
        <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-6">
          <div className="text-sm font-bold text-slate-900">
            Cổng Quản Trị Sàn OfficeHub B2B Enterprise
          </div>
          <div className="text-xs font-medium text-slate-600">
            {authUser?.fullName || 'Platform Admin'} ({authUser?.email || 'admin@officehub.vn'})
          </div>
        </header>
        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
};
