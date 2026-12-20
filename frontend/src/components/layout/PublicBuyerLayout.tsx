import React, { useEffect, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Award,
  Bell,
  ClipboardCheck,
  Flame,
  Gavel,
  LogOut,
  MessageSquareWarning,
  Package,
  ReceiptText,
  Search,
  ShoppingBag,
  ShoppingCart,
  Sparkles,
  UserCircle2,
  Wallet,
} from 'lucide-react';
import { BuyerNotification, ecosystemApi } from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';
import { useCartStore } from '../../stores/cartStore';
import { useWalletStore } from '../../stores/walletStore';
import { ChatDrawer } from '../ecosystem/ChatDrawer';
import { LoginModal } from '../ui/LoginModal';
import { StatusBadge, formatVnd } from '../ui/StatusBadge';

export const PublicBuyerLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const navigate = useNavigate();
  const { isAuthenticated, authUser, logout, requireAuthOrRun } = useAuthStore();
  const { items: cartItems, lastAddedBanner, clearBanner } = useCartStore();
  const { wallet, fetchWallet } = useWalletStore();

  const [searchTerm, setSearchTerm] = useState('');
  const [notifOpen, setNotifOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifications, setNotifications] = useState<BuyerNotification[]>([]);

  const isBuyer =
    isAuthenticated &&
    authUser &&
    authUser.role !== 'SHOP_OWNER' &&
    authUser.role !== 'PLATFORM_ADMIN';

  useEffect(() => {
    if (isBuyer) {
      fetchWallet();
      ecosystemApi
        .listBuyerNotifications(1, 8)
        .then((res) => {
          setUnreadCount(res.unreadCount);
          setNotifications(res.notifications);
        })
        .catch(() => {});
    } else {
      setUnreadCount(0);
      setNotifications([]);
    }
  }, [isBuyer, authUser?.userId, fetchWallet]);

  const totalCartQty = cartItems.reduce((acc, i) => acc + i.qty, 0);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchTerm.trim();
    navigate(q ? `/catalog?search=${encodeURIComponent(q)}` : '/catalog');
  };

  const handleOpenCart = () => {
    requireAuthOrRun(() => navigate('/cart'));
  };

  const handleMarkRead = async (notifId: string) => {
    try {
      const res = await ecosystemApi.markBuyerNotificationRead(notifId);
      setUnreadCount(res.unreadCount);
      setNotifications((prev) =>
        prev.map((n) => (n.notification_id === notifId ? { ...n, is_read: true } : n)),
      );
    } catch {
      // Ignore
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await ecosystemApi.markAllBuyerNotificationsRead();
      setUnreadCount(0);
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      // Ignore
    }
  };

  const buyerNavLinks = [
    { to: '/flash-sales', label: 'Flash Sale & AI', icon: Flame },
    { to: '/catalog', label: 'Danh Mục B2B', icon: ShoppingBag },
    { to: '/storefront', label: '3 Gian Hàng Shop', icon: Package },
    { to: '/orders', label: 'Đơn Hàng & Hóa Đơn', icon: ReceiptText },
    { to: '/purchase-requests', label: 'Duyệt PR', icon: ClipboardCheck },
    { to: '/wallet', label: 'Ví & Công Nợ', icon: Wallet },
    { to: '/tenders', label: 'Đấu Thầu RFQ', icon: Gavel },
    { to: '/post-sale', label: 'Hậu Mãi & RMA', icon: MessageSquareWarning },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      {/* Tier 1: Top Utility Bar (Enterprise Navy) */}
      <div className="bg-slate-900 text-xs text-slate-200">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-1.5">
          <div className="flex items-center gap-4">
            <Link to="/register-shop" className="hover:text-orange-400">
              Mở Shop trên OfficeHub
            </Link>
            <span className="text-slate-600">|</span>
            <Link to="/storefront" className="hover:text-orange-400">
              3 Gian Hàng Chính Hãng
            </Link>
            <span className="hidden text-slate-600 sm:inline">|</span>
            <span className="hidden text-slate-400 sm:inline">
              VietQR Vietcombank 9344566957 • AWS Serverless
            </span>
          </div>

          <div className="flex items-center gap-3">
            {isAuthenticated && authUser ? (
              <>
                <StatusBadge status={authUser.kybStatus} />
                <Link
                  to="/profile"
                  className="inline-flex items-center gap-1 font-medium text-white hover:text-orange-300"
                >
                  <UserCircle2 className="h-3.5 w-3.5" />
                  <span>{authUser.fullName}</span>
                </Link>
                {authUser.role === 'SHOP_OWNER' && (
                  <Link
                    to="/seller/dashboard"
                    className="rounded bg-orange-600 px-2 py-0.5 font-semibold text-white hover:bg-orange-500"
                  >
                    Vào Kênh Shop
                  </Link>
                )}
                {authUser.role === 'PLATFORM_ADMIN' && (
                  <Link
                    to="/admin/dashboard"
                    className="rounded bg-orange-600 px-2 py-0.5 font-semibold text-white hover:bg-orange-500"
                  >
                    Vào Portal Admin
                  </Link>
                )}
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    navigate('/');
                  }}
                  className="inline-flex items-center gap-1 text-slate-300 hover:text-rose-400"
                >
                  <LogOut className="h-3.5 w-3.5" /> Đăng xuất
                </button>
              </>
            ) : (
              <>
                <Link to="/register" className="font-semibold hover:text-orange-400">
                  Đăng ký Khách hàng B2B
                </Link>
                <span className="text-slate-600">|</span>
                <Link to="/login" className="font-semibold text-orange-400 hover:text-orange-300">
                  Đăng nhập
                </Link>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Tier 2: Main Sticky Header (Shopee x Lazada Hybrid) */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3">
          <Link to="/" className="flex items-center gap-2.5 shrink-0">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-orange-600 text-base font-extrabold text-white shadow-sm">
              OH
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="text-base font-extrabold tracking-tight text-slate-900">
                  OfficeHub B2B
                </span>
                <span className="rounded bg-orange-50 px-1.5 py-0.5 text-[10px] font-bold text-orange-700 border border-orange-200">
                  MALL
                </span>
              </div>
              <p className="text-[11px] text-slate-500">
                {authUser ? authUser.companyName : 'Sàn TMĐT Doanh Nghiệp Đa Cửa Hàng'}
              </p>
            </div>
          </Link>

          {/* Search Bar (50-55% width) */}
          <form onSubmit={handleSearch} className="flex flex-1 min-w-[240px] max-w-2xl">
            <div className="flex w-full overflow-hidden rounded-lg border-2 border-orange-600 bg-white">
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Tìm giấy in A4, mực Canon, ghế công thái học, mã SKU..."
                className="w-full px-3.5 py-2 text-sm text-slate-800 focus:outline-none"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 bg-orange-600 px-4 text-sm font-semibold text-white hover:bg-orange-700"
              >
                <Search className="h-4 w-4" />
                <span className="hidden sm:inline">Tìm kiếm</span>
              </button>
            </div>
          </form>

          {/* Right Actions: AI Copilot, Buyer Bell, Wallet, Cart */}
          <div className="flex items-center gap-2.5">
            <Link
              to="/flash-sales"
              title="Trợ lý AI Mua sắm B2B"
              className="hidden md:inline-flex items-center gap-1 rounded-lg border border-orange-200 bg-orange-50 px-2.5 py-2 text-xs font-semibold text-orange-700 hover:bg-orange-100"
            >
              <Sparkles className="h-3.5 w-3.5" /> AI Copilot
            </Link>

            {isBuyer && (
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setNotifOpen((v) => !v)}
                  className="relative rounded-lg border border-slate-200 bg-white p-2 text-slate-700 hover:border-orange-300 hover:bg-orange-50"
                  title="Thông báo của bạn"
                >
                  <Bell className="h-4 w-4" />
                  {unreadCount > 0 && (
                    <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">
                      {unreadCount}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-xl z-40">
                    <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-2">
                      <span className="text-xs font-bold text-slate-900">
                        Thông báo ({unreadCount} chưa đọc)
                      </span>
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          onClick={handleMarkAllRead}
                          className="text-[11px] font-semibold text-orange-600 hover:underline"
                        >
                          Đọc tất cả
                        </button>
                      )}
                    </div>
                    {notifications.length === 0 ? (
                      <p className="py-4 text-center text-xs text-slate-400">
                        Chưa có thông báo mới.
                      </p>
                    ) : (
                      <div className="max-h-72 space-y-1.5 overflow-y-auto">
                        {notifications.map((n) => (
                          <button
                            key={n.notification_id}
                            type="button"
                            onClick={() => handleMarkRead(n.notification_id)}
                            className={`w-full rounded-lg p-2 text-left text-xs transition ${
                              n.is_read
                                ? 'bg-slate-50 text-slate-500'
                                : 'bg-orange-50/70 text-slate-800 border border-orange-100'
                            }`}
                          >
                            <div className="font-semibold">{n.title}</div>
                            <div className="mt-0.5 text-[11px] opacity-85">{n.message}</div>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {isBuyer && wallet && (
              <Link
                to="/wallet"
                className="hidden lg:inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-100 tabular-nums"
              >
                <Award className="h-3.5 w-3.5" />
                <span>{formatVnd(wallet.balance)}</span>
              </Link>
            )}

            <button
              type="button"
              onClick={handleOpenCart}
              className="relative inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:border-orange-400 hover:bg-orange-50"
            >
              <ShoppingCart className="h-4 w-4 text-orange-600" />
              <span>Giỏ hàng</span>
              {totalCartQty > 0 && (
                <span className="rounded-full bg-orange-600 px-1.5 py-0.5 text-[10px] font-bold text-white tabular-nums">
                  {totalCartQty}
                </span>
              )}
            </button>
          </div>
        </div>

        {/* Tier 3: Sub-Nav (Shown for logged-in Buyers; Guest sees clean minimal store links) */}
        <div className="border-t border-slate-100 bg-slate-50/90">
          <div className="mx-auto flex max-w-7xl items-center gap-1 overflow-x-auto px-4 py-1.5 text-xs">
            {(isBuyer
              ? buyerNavLinks
              : buyerNavLinks.slice(0, 3)
            ).map((lnk) => {
              const Icon = lnk.icon;
              return (
                <NavLink
                  key={lnk.to}
                  to={lnk.to}
                  end={lnk.to === '/'}
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 py-1.5 font-medium transition ${
                      isActive
                        ? 'bg-orange-600 text-white shadow-xs'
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

      {lastAddedBanner && (
        <div className="bg-emerald-600 text-white">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-2 text-xs font-medium">
            <span>{lastAddedBanner}</span>
            <button
              type="button"
              onClick={clearBanner}
              className="rounded bg-white/20 px-2 py-0.5 hover:bg-white/30"
            >
              Đóng
            </button>
          </div>
        </div>
      )}

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">{children}</main>

      {/* Standard E-Commerce Footer */}
      <footer className="mt-10 border-t border-slate-200 bg-white">
        <div className="mx-auto grid max-w-7xl grid-cols-1 gap-6 px-4 py-8 text-xs text-slate-600 md:grid-cols-4">
          <div>
            <div className="text-sm font-extrabold text-slate-900">OfficeHub B2B Enterprise</div>
            <p className="mt-2 leading-relaxed text-slate-500">
              Sàn TMĐT cung ứng văn phòng phẩm, thiết bị in ấn & nội thất B2B trên kiến trúc AWS Serverless.
            </p>
          </div>
          <div>
            <div className="font-bold text-slate-900">3 Gian Hàng Chính Hãng</div>
            <ul className="mt-2 space-y-1">
              <li>An Phát Paper & Stationery</li>
              <li>Minh Long Printing Supplies</li>
              <li>Hoàng Gia Office Furniture</li>
            </ul>
          </div>
          <div>
            <div className="font-bold text-slate-900">Thanh Toán & Hóa Đơn VAT</div>
            <ul className="mt-2 space-y-1">
              <li>VietQR Vietcombank — STK: 9344566957</li>
              <li>Chủ TK: TRAN THANH LUON</li>
              <li>Ví OfficeHub B2B & Công nợ Net-30</li>
            </ul>
          </div>
          <div>
            <div className="font-bold text-slate-900">Hỗ Trợ Doanh Nghiệp</div>
            <ul className="mt-2 space-y-1">
              <li>Đăng ký KYB & Cấp hạn mức tự động</li>
              <li>Đấu thầu ngược RFQ đa nhà cung cấp</li>
              <li>Đổi trả RMA & Trọng tài sàn 24/7</li>
            </ul>
          </div>
        </div>
      </footer>

      {isAuthenticated && <ChatDrawer />}
      <LoginModal />
    </div>
  );
};
