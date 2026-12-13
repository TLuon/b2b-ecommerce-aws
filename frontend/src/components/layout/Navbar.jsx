import React from 'react'
import {
  Bell,
  Building2,
  ClipboardCheck,
  ShoppingCart,
  Store,
  UserCircle2,
} from 'lucide-react'
import { useAppStore } from '../../stores/useAppStore'

export default function Navbar() {
  const {
    page,
    setPage,
    users,
    currentUser,
    switchUser,
    cartItems,
    unreadCount,
    selectedShopId,
  } = useAppStore()

  const totalCartLines = cartItems.length
  const isSeller = currentUser?.role === 'SHOP_OWNER'

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        {/* Brand */}
        <button
          onClick={() => setPage('catalog')}
          className="flex items-center gap-2 text-left"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white shadow-sm">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-bold leading-tight text-slate-900">
              OfficeHub B2B
            </div>
            <div className="text-xs text-slate-500">
              Core Marketplace &amp; Saga Cloud
            </div>
          </div>
        </button>

        {/* Primary Nav */}
        <nav className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
          <button
            onClick={() => setPage('catalog')}
            className={`rounded-lg px-3 py-1.5 transition ${
              page === 'catalog' || page === 'product'
                ? 'bg-blue-50 text-blue-700'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            Danh mục 3 Shop
          </button>

          <button
            onClick={() => setPage('storefront')}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition ${
              page === 'storefront'
                ? 'bg-blue-50 text-blue-700'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Store className="h-4 w-4" />
            Gian hàng
          </button>

          <button
            onClick={() => setPage('cart')}
            className={`relative flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition ${
              page === 'cart'
                ? 'bg-blue-50 text-blue-700'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <ShoppingCart className="h-4 w-4" />
            Giỏ hàng
            {totalCartLines > 0 && (
              <span className="ml-0.5 rounded-full bg-blue-600 px-1.5 py-0.5 text-xs font-bold text-white">
                {totalCartLines}
              </span>
            )}
          </button>

          <button
            onClick={() => setPage('checkout')}
            className={`rounded-lg px-3 py-1.5 transition ${
              page === 'checkout'
                ? 'bg-blue-50 text-blue-700'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            Thanh toán &amp; VietQR
          </button>

          <button
            onClick={() => setPage('pr-inbox')}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition ${
              page === 'pr-inbox'
                ? 'bg-blue-50 text-blue-700'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <ClipboardCheck className="h-4 w-4" />
            Duyệt PR
          </button>

          <button
            onClick={() => setPage('seller')}
            className={`relative flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition ${
              page === 'seller'
                ? 'bg-amber-50 text-amber-800'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Bell className={`h-4 w-4 ${unreadCount > 0 ? 'animate-bounce text-red-600' : ''}`} />
            Cổng Shop {isSeller ? `(${selectedShopId.replace('SHOP-', '')})` : ''}
            {unreadCount > 0 && (
              <span className="rounded-full bg-red-600 px-1.5 py-0.5 text-xs font-bold text-white">
                {unreadCount}
              </span>
            )}
          </button>
        </nav>

        {/* Live Role Switcher from DB */}
        <div className="flex items-center gap-2">
          <UserCircle2 className="h-5 w-5 text-slate-400" />
          <select
            aria-label="Chuyển vai trò"
            value={currentUser?.userId || ''}
            onChange={(e) => switchUser(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 shadow-sm focus:border-blue-500 focus:outline-none"
          >
            {users.map((u) => (
              <option key={u.userId} value={u.userId}>
                [{u.role}] {u.fullName} ({u.companyId})
              </option>
            ))}
          </select>
        </div>
      </div>
    </header>
  )
}
