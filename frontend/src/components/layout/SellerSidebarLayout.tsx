import React, { useEffect, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Bell,
  Box,
  Gavel,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  Receipt,
  Settings,
  Store,
  Tag,
  Truck,
  Warehouse,
} from 'lucide-react';
import { SellerDashboardSummary, ecosystemApi } from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';
import { StatusBadge } from '../ui/StatusBadge';

export const SellerSidebarLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const navigate = useNavigate();
  const { authUser, logout } = useAuthStore();
  const [summary, setSummary] = useState<SellerDashboardSummary | null>(null);

  useEffect(() => {
    ecosystemApi
      .sellerDashboardSummary()
      .then(setSummary)
      .catch(() => {});
  }, [authUser?.shopId]);

  const menuItems = [
    { to: '/seller/dashboard', label: 'Tổng Quan Shop', icon: LayoutDashboard },
    {
      to: '/seller/orders',
      label: 'Đơn Hàng & Giao Vận',
      icon: Truck,
      badge: summary?.pendingOrdersCount,
    },
    { to: '/seller/products', label: 'Quản Lý Sản Phẩm', icon: Box },
    { to: '/seller/inventory', label: 'Tồn Kho', icon: Warehouse },
    { to: '/seller/vouchers', label: 'Voucher & Khuyến Mãi', icon: Tag },
    { to: '/seller/tenders', label: 'Đấu Thầu RFQ', icon: Gavel },
    { to: '/seller/chat', label: 'Chat & Khiếu Nại', icon: MessageSquare },
    { to: '/seller/settlements', label: 'Đối Soát Doanh Thu', icon: Receipt },
    { to: '/seller/profile', label: 'Cấu Hình Gian Hàng', icon: Settings },
  ];

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Left Sidebar (Shopee Seller Centre style: white + orange accent) */}
      <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white">
        <div className="border-b border-slate-100 p-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-orange-600 text-white">
              <Store className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <div className="truncate text-sm font-bold text-slate-900">
                {summary?.shopName || authUser?.shopName || authUser?.shopId || 'Kênh Người Bán'}
              </div>
              <div className="mt-0.5">
                <StatusBadge status={summary?.shopStatus || authUser?.shopStatus || 'ACTIVE'} />
              </div>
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
                      ? 'bg-orange-50 text-orange-700 border-r-4 border-orange-600 font-semibold'
                      : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                  }`
                }
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.badge ? (
                  <span className="rounded-full bg-orange-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
                    {item.badge}
                  </span>
                ) : null}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-slate-100 p-3 space-y-2 text-xs">
          <Link
            to="/"
            className="block rounded-lg border border-slate-200 px-3 py-2 text-center font-medium text-slate-600 hover:bg-slate-50"
          >
            Xem Trang Sàn →
          </Link>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate('/login');
            }}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-100 px-3 py-2 font-semibold text-slate-700 hover:bg-rose-50 hover:text-rose-600"
          >
            <LogOut className="h-3.5 w-3.5" /> Đăng xuất
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-6">
          <div className="text-sm font-bold text-slate-800">
            OfficeHub Seller Centre — <span className="text-orange-600">{authUser?.shopId}</span>
          </div>
          <div className="flex items-center gap-3 text-xs">
            <Link
              to="/seller/orders"
              className="relative inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 font-medium text-slate-700 hover:bg-orange-50"
            >
              <Bell className="h-4 w-4 text-orange-600" />
              <span>Thông báo đơn mới</span>
              {(summary?.unreadNotificationsCount || 0) > 0 && (
                <span className="rounded-full bg-rose-600 px-1.5 text-[10px] font-bold text-white">
                  {summary?.unreadNotificationsCount}
                </span>
              )}
            </Link>
            <span className="font-medium text-slate-600">{authUser?.fullName}</span>
          </div>
        </header>
        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
};
