import React from 'react';
import { Link } from 'react-router-dom';
import { ShoppingCart, ShieldCheck, Package } from 'lucide-react';

export interface ProductCardItem {
  skuCode: string;
  shopId: string;
  shopName?: string;
  name: string;
  unit: string;
  moq: number;
  basePrice: number;
  resolvedPrice: number;
  discountPct?: number;
  availableQty: number;
  imageUrl?: string;
  categoryId?: string;
}

interface ProductCardProps {
  product: ProductCardItem;
  onAddToCart?: (product: ProductCardItem) => void;
}

export const ProductCard: React.FC<ProductCardProps> = ({ product, onAddToCart }) => {
  const hasDiscount = (product.discountPct || 0) > 0 || product.resolvedPrice < product.basePrice;
  const discountLabel =
    product.discountPct && product.discountPct > 0
      ? `-${product.discountPct}%`
      : hasDiscount
      ? `-${Math.round(((product.basePrice - product.resolvedPrice) / Math.max(1, product.basePrice)) * 100)}%`
      : null;

  return (
    <div className="group flex flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:border-orange-300 hover:shadow-md">
      <Link to={`/products/${product.skuCode}`} className="relative block aspect-square overflow-hidden bg-slate-100">
        <img
          src={product.imageUrl || '/static/uploads/products/A4-DD70/cover.webp'}
          alt={product.name}
          loading="lazy"
          className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
        />
        <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded bg-[#EE4D2D] px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white shadow">
          <ShieldCheck className="h-3 w-3" /> Mall
        </span>
        {discountLabel && (
          <span className="absolute right-2 top-2 rounded bg-amber-400 px-1.5 py-0.5 text-[11px] font-bold text-slate-900 shadow">
            {discountLabel}
          </span>
        )}
        {product.availableQty <= 0 && (
          <div className="absolute inset-0 flex items-center justify-center bg-slate-900/50 text-xs font-bold uppercase tracking-wider text-white">
            Tạm hết hàng
          </div>
        )}
      </Link>

      <div className="flex flex-1 flex-col p-3">
        <div className="mb-1 flex items-center justify-between gap-2 text-[11px] text-slate-500">
          <Link to={`/shops/${product.shopId}`} className="truncate font-medium text-blue-600 hover:underline">
            {product.shopName || product.shopId}
          </Link>
          <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">
            MOQ {product.moq}
          </span>
        </div>

        <Link
          to={`/products/${product.skuCode}`}
          className="mb-2 line-clamp-2 min-h-[2.5rem] text-sm font-semibold text-slate-800 hover:text-[#EE4D2D]"
        >
          {product.name}
        </Link>

        <div className="mt-auto">
          <div className="flex items-baseline gap-2">
            <span className="text-base font-bold text-[#EE4D2D]">
              {product.resolvedPrice.toLocaleString('vi-VN')}đ
            </span>
            <span className="text-[11px] text-slate-400">/{product.unit}</span>
          </div>
          {hasDiscount && (
            <div className="text-xs text-slate-400 line-through">
              {product.basePrice.toLocaleString('vi-VN')}đ
            </div>
          )}

          <div className="mt-2 flex items-center justify-between border-t border-slate-100 pt-2 text-[11px] text-slate-500">
            <span className="inline-flex items-center gap-1">
              <Package className="h-3.5 w-3.5 text-emerald-600" />
              Kho: <strong className="text-slate-700">{product.availableQty}</strong>
            </span>
            {onAddToCart && (
              <button
                type="button"
                disabled={product.availableQty <= 0}
                onClick={() => onAddToCart(product)}
                className="inline-flex items-center gap-1 rounded-lg bg-orange-50 px-2.5 py-1 text-xs font-semibold text-[#EE4D2D] transition hover:bg-[#EE4D2D] hover:text-white disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ShoppingCart className="h-3.5 w-3.5" />
                Thêm
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
