import React, { useEffect } from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  Award,
  Building2,
  ClipboardCheck,
  Flame,
  Gavel,
  MessageSquareWarning,
  Package,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Store,
  Truck,
  Wallet,
} from 'lucide-react';
import { useAuthStore } from '../../stores/authStore';
import { useCartStore } from '../../stores/cartStore';
import { useWalletStore } from '../../stores/walletStore';
import { ChatDrawer } from '../ecosystem/ChatDrawer';
import { RoleSwitcher } from './RoleSwitcher';
import { formatVnd, StatusBadge } from './StatusBadge';

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { activeUser, loadDemoUsers } = useAuthStore();
  const { items: cartItems, lastAddedBanner, clearBanner } = useCartStore();
  const { wallet, fetchWallet } = useWalletStore();

  useEffect(() => {
    loadDemoUsers();
  }, [loadDemoUsers]);

  useEffect(() => {
    if (
      activeUser &&
      activeUser.role !== 'SHOP_OWNER' &&
      activeUser.role !== 'PLATFORM_ADMIN'
    ) {
      fetchWallet();
    }
  }, [activeUser?.user_id, activeUser?.role, fetchWallet]);

  const totalCartQty = cartItems.reduce((acc, i) => acc + i.qty, 0);

  const buyerLinks = [
    { to: '/', label: 'Flash Sale & AI Copilot', icon: Flame },
    { to: '/catalog', label: 'Danh Mục B2B', icon: ShoppingBag },
    { to: '/storefront', label: 'Gian Hàng Shop', icon: Package },
    { to: '/cart', label: 'Giỏ Hàng & Checkout', icon: ShoppingCart },
    { to: '/purchase-requests', label: 'Duyệt PR', icon: ClipboardCheck },
    { to: '/wallet', label: 'Ví Sàn & Điểm Thưởng', icon: Wallet },
    { to: '/tenders', label: 'Đấu Thầu Ngược B2B', icon: Gavel },
    { to: '/post-sale', label: 'Hậu Mãi & Khiếu Nại', icon: MessageSquareWarning },
  ];

  const sellerLinks = [
    { to: '/seller', label: 'Shop: Voucher, Thầu & Khiếu Nại', icon: Store },
    { to: '/seller/orders', label: 'Shop: Đơn Hàng & Giao Vận', icon: Truck },
  ];

  const adminLinks = [
    { to: '/admin/operations', label: 'Admin: KYB, Shop, Đối Soát & Trọng Tài', icon: ShieldCheck },
    { to: '/admin/cloud-ops', label: 'Admin: Saga, Chaos & Athena SQL', icon: Activity },
  ];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-orange-600 text-white font-bold shadow-sm">
              OH
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-bold text-slate-900">OfficeHub B2B Enterprise</span>
                <span className="rounded bg-orange-50 px-1.5 py-0.5 text-[10px] font-semibold text-orange-700 border border-orange-200">
                  AWS Serverless
                </span>
              </div>
              <p className="text-xs text-slate-500">
                {activeUser ? `${activeUser.company_name} (${activeUser.company_id})` : 'Đang tải phiên làm việc...'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {activeUser && <StatusBadge status={activeUser.kyb_status} />}

            {wallet && activeUser?.role !== 'SHOP_OWNER' && activeUser?.role !== 'PLATFORM_ADMIN' && (
              <NavLink
                to="/wallet"
                className="flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
              >
                <Award className="h-3.5 w-3.5" />
                <span>Ví: {formatVnd(wallet.balance)}</span>
                <span className="text-[10px] opacity-80">({wallet.membershipTier})</span>
              </NavLink>
            )}

            <NavLink
              to="/cart"
              className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-orange-50 hover:border-orange-300"
              title="Mở Giỏ hàng đa shop dùng chung (A <-> B)"
            >
              <ShoppingCart className="h-3.5 w-3.5 text-orange-600" />
              <span>Giỏ ({cartItems.length} SKU / {totalCartQty} sp)</span>
            </NavLink>

            <RoleSwitcher />
          </div>
        </div>

        {/* Navigation Bar across 3 Role Portals */}
        <div className="border-t border-slate-100 bg-slate-50/80">
          <div className="mx-auto flex max-w-7xl items-center gap-1 overflow-x-auto px-4 py-2 text-xs">
            <span className="mr-1 inline-flex items-center gap-1 font-semibold text-slate-400">
              <Building2 className="h-3.5 w-3.5" /> Buyer:
            </span>
            {buyerLinks.map((lnk) => {
              const Icon = lnk.icon;
              return (
                <NavLink
                  key={lnk.to}
                  to={lnk.to}
                  end={lnk.to === '/'}
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 py-1.5 font-medium transition ${
                      isActive
                        ? 'bg-orange-600 text-white shadow-sm'
                        : 'text-slate-600 hover:bg-white hover:text-slate-900'
                    }`
                  }
                >
                  <Icon className="h-3.5 w-3.5" />
                  {lnk.label}
                </NavLink>
              );
            })}

            <span className="mx-2 text-slate-300">|</span>
            <span className="mr-1 font-semibold text-slate-400">Seller:</span>
            {sellerLinks.map((lnk) => {
              const Icon = lnk.icon;
              return (
                <NavLink
                  key={lnk.to}
                  to={lnk.to}
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 py-1.5 font-medium transition ${
                      isActive
                        ? 'bg-indigo-600 text-white shadow-sm'
                        : 'text-slate-600 hover:bg-white hover:text-slate-900'
                    }`
                  }
                >
                  <Icon className="h-3.5 w-3.5" />
                  {lnk.label}
                </NavLink>
              );
            })}

            <span className="mx-2 text-slate-300">|</span>
            <span className="mr-1 font-semibold text-slate-400">Admin:</span>
            {adminLinks.map((lnk) => {
              const Icon = lnk.icon;
              return (
                <NavLink
                  key={lnk.to}
                  to={lnk.to}
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 py-1.5 font-medium transition ${
                      isActive
                        ? 'bg-slate-900 text-white shadow-sm'
                        : 'text-slate-600 hover:bg-white hover:text-slate-900'
                    }`
                  }
                >
                  <Icon className="h-3.5 w-3.5" />
                  {lnk.label}
                </NavLink>
              );
            })}
          </div>
        </div>
      </header>

      {/* Cart Feedback Toast */}
      {lastAddedBanner && (
        <div className="mx-auto mt-3 max-w-7xl px-4">
          <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            <span>{lastAddedBanner}</span>
            <button
              type="button"
              onClick={clearBanner}
              className="text-xs font-semibold text-emerald-700 hover:underline"
            >
              Đóng
            </button>
          </div>
        </div>
      )}

      {/* Page Body */}
      <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>

      {/* Screen 2: Floating Real-Time Chat Drawer (Buyer <-> Shop) */}
      <ChatDrawer />
    </div>
  );
};
