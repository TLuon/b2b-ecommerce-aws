import { create } from 'zustand';

export interface CartItem {
  shopId: string;
  skuCode: string;
  name: string;
  qty: number;
  unitPrice: number;
}

interface CartState {
  items: CartItem[];
  lastAddedBanner: string | null;
  addItems: (newItems: CartItem[], sourceLabel?: string) => void;
  updateQty: (shopId: string, skuCode: string, qty: number) => void;
  removeItem: (shopId: string, skuCode: string) => void;
  clearCart: () => void;
  clearBanner: () => void;
}

export const useCartStore = create<CartState>((set) => ({
  items: [],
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
      return {
        items: merged,
        lastAddedBanner: sourceLabel
          ? `Đã thêm ${newItems.length} sản phẩm từ ${sourceLabel} vào giỏ đa shop.`
          : `Đã thêm ${newItems.length} sản phẩm vào giỏ.`,
      };
    }),

  updateQty: (shopId, skuCode, qty) =>
    set((state) => ({
      items:
        qty <= 0
          ? state.items.filter((i) => !(i.shopId === shopId && i.skuCode === skuCode))
          : state.items.map((i) =>
              i.shopId === shopId && i.skuCode === skuCode ? { ...i, qty } : i,
            ),
    })),

  removeItem: (shopId, skuCode) =>
    set((state) => ({
      items: state.items.filter((i) => !(i.shopId === shopId && i.skuCode === skuCode)),
    })),

  clearCart: () => set({ items: [], lastAddedBanner: null }),
  clearBanner: () => set({ lastAddedBanner: null }),
}));
