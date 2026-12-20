import { create } from 'zustand'
import { api } from '../services/api'
import { useCartStore } from './cartStore'

function syncToSharedCart(items) {
  const existing = useCartStore.getState().items
  const mapped = items.map((it) => {
    const prev = existing.find((e) => e.skuCode === it.skuCode)
    return {
      shopId: prev?.shopId || '',
      skuCode: it.skuCode,
      name: prev?.name || it.skuCode,
      qty: it.qty,
      unitPrice: prev?.unitPrice || 0,
    }
  })
  useCartStore.getState().setItems(mapped)
}

export const useAppStore = create((set, get) => ({
  // Active navigation & selected entities
  page: 'catalog', // catalog | storefront | product | cart | checkout | pr-inbox | seller
  selectedShopId: 'SHOP-ANPHAT',
  selectedSkuCode: null,
  activeOrderId: null,

  // Real users loaded from DB for Role Switcher
  users: [],
  currentUser: null,
  loadingUsers: false,

  // Multi-shop cart items [{ skuCode, qty }] + live server pricing result
  cartItems: useCartStore.getState().items.map((i) => ({ skuCode: i.skuCode, qty: i.qty })),
  cartPricing: null,
  cartError: null,

  // Seller real-time bell notifications
  notifications: [],
  unreadCount: 0,
  toastNotification: null,

  setPage: (page, extra = {}) => set({ page, ...extra }),

  openStorefront: (shopId) => set({ page: 'storefront', selectedShopId: shopId }),
  openProduct: (skuCode) => set({ page: 'product', selectedSkuCode: skuCode }),
  openCheckoutWithOrder: (orderId) => set({ page: 'checkout', activeOrderId: orderId }),

  loadUsers: async () => {
    set({ loadingUsers: true })
    try {
      const data = await api.getUsers()
      const users = data.users || []
      const existing = get().currentUser
      const nextUser =
        (existing && users.find((u) => u.userId === existing.userId)) ||
        users.find((u) => u.userId === 'u-bm-req') ||
        users[0] ||
        null
      set({ users, currentUser: nextUser, loadingUsers: false })
    } catch {
      set({ loadingUsers: false })
    }
  },

  switchUser: (userId) => {
    const found = get().users.find((u) => u.userId === userId)
    if (!found) return
    const nextState = { currentUser: found }
    if (found.role === 'SHOP_OWNER' && found.shopId) {
      nextState.selectedShopId = found.shopId
      nextState.page = 'seller'
    } else if (found.role === 'APPROVER') {
      nextState.page = 'pr-inbox'
    } else if (get().page === 'seller') {
      nextState.page = 'catalog'
    }
    set(nextState)
    if (get().cartItems.length > 0) {
      get().refreshCartPricing()
    }
  },

  addToCart: async (skuCode, qty) => {
    const current = [...get().cartItems]
    const idx = current.findIndex((i) => i.skuCode === skuCode)
    if (idx >= 0) {
      current[idx] = { ...current[idx], qty: current[idx].qty + qty }
    } else {
      current.push({ skuCode, qty })
    }
    set({ cartItems: current })
    syncToSharedCart(current)
    await get().refreshCartPricing()
  },

  updateCartQty: async (skuCode, qty) => {
    const current = get().cartItems
      .map((i) => (i.skuCode === skuCode ? { ...i, qty } : i))
      .filter((i) => i.qty > 0)
    set({ cartItems: current })
    syncToSharedCart(current)
    await get().refreshCartPricing()
  },

  removeFromCart: async (skuCode) => {
    const current = get().cartItems.filter((i) => i.skuCode !== skuCode)
    set({ cartItems: current })
    syncToSharedCart(current)
    if (current.length === 0) {
      set({ cartPricing: null, cartError: null })
    } else {
      await get().refreshCartPricing()
    }
  },

  clearCart: () => {
    useCartStore.getState().clearCart()
    set({ cartItems: [], cartPricing: null, cartError: null })
  },

  refreshCartPricing: async () => {
    const items = get().cartItems
    if (!items.length) {
      set({ cartPricing: null, cartError: null })
      return
    }
    const companyId = get().currentUser?.companyId || 'COMP-001'
    try {
      const pricing = await api.priceCart({ companyId, items })
      set({ cartPricing: pricing, cartError: null })
    } catch (err) {
      set({ cartPricing: null, cartError: err.message })
    }
  },

  pollShopNotifications: async (shopId) => {
    if (!shopId) return
    try {
      const prevUnread = get().unreadCount
      const data = await api.getShopNotifications(shopId)
      const nextUnread = data.unreadCount || 0
      const nextNotifs = data.notifications || []
      const toast =
        nextUnread > prevUnread && nextNotifs.length > 0 ? nextNotifs[0] : get().toastNotification
      set({
        notifications: nextNotifs,
        unreadCount: nextUnread,
        toastNotification: toast,
      })
    } catch {
      // ignore transient polling errors
    }
  },

  dismissToast: () => set({ toastNotification: null }),
}))
