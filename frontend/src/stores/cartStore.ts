import { create } from 'zustand';

export interface CartItem {
  shopId: string;
  skuCode: string;
  name: string;
  qty: number;
  unitPrice: number;
}

const CART_STORAGE_KEY = 'officehub_cart_items';

function loadStoredCart(): CartItem[] {
  try {
    const raw =
      typeof sessionStorage !== 'undefined' ? sessionStorage.getItem(CART_STORAGE_KEY) : null;
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveStoredCart(items: CartItem[]): void {
  try {
    if (typeof sessionStorage !== 'undefined') {
      sessionStorage.setItem(CART_STORAGE_KEY, JSON.stringify(items));
    }
  } catch {
    // Ignore storage errors
  }
}

interface CartState {
  items: CartItem[];
  lastAddedBanner: string | null;
  addItems: (newItems: CartItem[], sourceLabel?: string) => void;
  setItems: (items: CartItem[]) => void;
  updateQty: (shopId: string, skuCode: string, qty: number) => void;
  removeItem: (shopId: string, skuCode: string) => void;
  clearCart: () => void;
  clearBanner: () => void;
}

export const useCartStore = create<CartState>((set) => ({
  items: loadStoredCart(),
  lastAddedBanner: null,

  addItems: (newItems, sourceLabel) =>
    set((state) => {
      const merged = [...state.items];
      for (const incoming of newItems) {
        const idx = merged.findIndex(
          (i) => i.shopId === incoming.shopId && i.skuCode === incoming.skuCode,
        );
        if (idx >= 0) {
          merged[idx] = {
            ...merged[idx],
            qty: merged[idx].qty + incoming.qty,
            unitPrice: incoming.unitPrice || merged[idx].unitPrice,
          };
        } else {
          merged.push({ ...incoming });
        }
      }
      saveStoredCart(merged);
      return {
        items: merged,
        lastAddedBanner: sourceLabel
          ? `Đã thêm ${newItems.length} sản phẩm từ ${sourceLabel} vào giỏ đa shop.`
          : `Đã thêm ${newItems.length} sản phẩm vào giỏ.`,
      };
    }),

  setItems: (items) => {
    saveStoredCart(items);
    set({ items });
  },

  updateQty: (shopId, skuCode, qty) =>
    set((state) => {
      const next =
        qty <= 0
          ? state.items.filter((i) => !(i.shopId === shopId && i.skuCode === skuCode))
          : state.items.map((i) =>
              i.shopId === shopId && i.skuCode === skuCode ? { ...i, qty } : i,
            );
      saveStoredCart(next);
      return { items: next };
    }),

  removeItem: (shopId, skuCode) =>
    set((state) => {
      const next = state.items.filter((i) => !(i.shopId === shopId && i.skuCode === skuCode));
      saveStoredCart(next);
      return { items: next };
    }),

  clearCart: () => {
    saveStoredCart([]);
    set({ items: [], lastAddedBanner: null });
  },
  clearBanner: () => set({ lastAddedBanner: null }),
}));
