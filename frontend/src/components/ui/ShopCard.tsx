import React from 'react';
import { Link } from 'react-router-dom';
import { Store, Star, Package, ArrowRight } from 'lucide-react';

export interface ShopCardItem {
  shopId: string;
  name: string;
  category?: string;
  description?: string;
  logoUrl?: string;
  bannerUrl?: string;
  productCount?: number;
  rating?: number;
}

interface ShopCardProps {
  shop: ShopCardItem;
}

export const ShopCard: React.FC<ShopCardProps> = ({ shop }) => {
  return (
    <Link
      to={`/shops/${shop.shopId}`}
      className="group flex flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-md"
    >
      <div className="relative h-28 w-full overflow-hidden bg-gradient-to-r from-blue-600 to-indigo-700">
        {shop.bannerUrl && (
          <img
            src={shop.bannerUrl}
            alt={shop.name}
            loading="lazy"
            className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
          />
        )}
        <span className="absolute right-2.5 top-2.5 rounded-full bg-white/90 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-[#EE4D2D] shadow">
          Official Mall
        </span>
      </div>

      <div className="relative flex flex-1 flex-col px-4 pb-4 pt-8">
        <div className="absolute -top-7 left-4 h-14 w-14 overflow-hidden rounded-xl border-2 border-white bg-white shadow-md">
          {shop.logoUrl ? (
            <img src={shop.logoUrl} alt={shop.name} className="h-full w-full object-cover" />
          ) : (
            <div className="flex h-full w-full items-center justify-center bg-blue-50 text-blue-600">
              <Store className="h-6 w-6" />
            </div>
          )}
        </div>

        <h3 className="text-base font-bold text-slate-900 group-hover:text-blue-700">{shop.name}</h3>
        <p className="mt-0.5 text-xs font-medium text-blue-600">{shop.category || 'Nhà cung cấp B2B'}</p>
        {shop.description && (
          <p className="mt-1.5 line-clamp-2 text-xs text-slate-500">{shop.description}</p>
        )}

        <div className="mt-auto flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-600">
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1 font-medium">
              <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
              {(shop.rating || 4.9).toFixed(1)}
            </span>
            <span className="inline-flex items-center gap-1">
              <Package className="h-3.5 w-3.5 text-slate-400" />
              {shop.productCount ?? 0} SKU
            </span>
          </div>
          <span className="inline-flex items-center gap-1 font-semibold text-[#EE4D2D] group-hover:translate-x-0.5 transition">
            Xem Shop <ArrowRight className="h-3.5 w-3.5" />
          </span>
        </div>
      </div>
    </Link>
  );
};
