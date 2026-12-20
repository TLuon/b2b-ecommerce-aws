import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, ShoppingCart, ShieldCheck, Store, CheckCircle2, Layers } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { useAuthStore } from '../stores/authStore';
import { useCartStore } from '../stores/cartStore';
import { SkeletonLoader } from '../components/ui/SkeletonLoader';
import { EmptyState } from '../components/ui/EmptyState';
import { requireAuthOrRun } from '../utils/authGuard';

export const ProductDetailPage: React.FC = () => {
  const { sku } = useParams<{ sku: string }>();
  const navigate = useNavigate();
  const activeUser = useAuthStore((s) => s.activeUser);

  const [product, setProduct] = useState<any>(null);
  const [selectedImg, setSelectedImg] = useState<string>('');
  const [qty, setQty] = useState<number>(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      if (!sku) return;
      setLoading(true);
      try {
        const compParam = activeUser?.company_id ? `?companyId=${encodeURIComponent(activeUser.company_id)}` : '';
        const data = await apiRequest<any>(`/api/v1/products/${encodeURIComponent(sku)}${compParam}`);
        if (!mounted) return;
        setProduct(data);
        setSelectedImg(data.imageUrl || '/static/uploads/products/A4-DD70/cover.webp');
        setQty(data.moq || 1);
      } catch (err: any) {
        if (mounted) setError(err?.message || 'Không tìm thấy sản phẩm.');
      } finally {
        if (mounted) setLoading(false);
      }
    };
    load();
    return () => {
      mounted = false;
    };
  }, [sku, activeUser?.company_id]);

  // Re-evaluate live tiered price when qty changes
  const computeLivePrice = (): number => {
    if (!product) return 0;
    let unit = product.resolvedPrice || product.basePrice || 0;
    const tiers = Array.isArray(product.tieredPrices) ? product.tieredPrices : [];
    for (const t of tiers) {
      const minQ = Number(t.min_qty || 0);
      const maxQ = t.max_qty != null ? Number(t.max_qty) : Infinity;
      if (qty >= minQ && qty <= maxQ) {
        unit = Number(t.unit_price || unit);
      }
    }
    return unit;
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-8">
        <SkeletonLoader count={2} variant="product" />
      </div>
    );
  }

  if (error || !product) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <EmptyState
          title="Không tìm thấy sản phẩm"
          description={error || 'Sản phẩm có thể đã ngưng bán hoặc chờ duyệt.'}
          action={
            <Link to="/catalog" className="rounded-xl bg-[#EE4D2D] px-4 py-2 text-xs font-bold text-white">
              Quay lại Danh mục
            </Link>
          }
        />
      </div>
    );
  }

  const gallery = [product.imageUrl, ...(product.galleryUrls || [])].filter(Boolean);
  const liveUnitPrice = computeLivePrice();
  const step = Math.max(1, Number(product.orderIncrement || 1));
  const minQty = Math.max(1, Number(product.moq || 1));

  const handleOrder = () => {
    requireAuthOrRun(() => {
      useCartStore.getState().addItems(
        [
          {
            shopId: product.shopId || product.shop_id,
            skuCode: product.skuCode || product.sku_code,
            name: product.name,
            qty,
            unitPrice: liveUnitPrice,
          },
        ],
        product.shopName || product.shopId || 'Gian hàng B2B',
      );
      navigate('/cart');
    });
  };

  return (
    <div>
      <div className="mx-auto max-w-6xl py-2">
        <Link to="/catalog" className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900">
          <ArrowLeft className="h-4 w-4" /> Danh mục B2B
        </Link>

        <div className="grid grid-cols-1 gap-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm md:grid-cols-12">
          {/* Left Gallery */}
          <div className="md:col-span-5">
            <div className="aspect-square overflow-hidden rounded-2xl border border-slate-200 bg-slate-100">
              <img src={selectedImg} alt={product.name} className="h-full w-full object-cover" />
            </div>
            <div className="mt-3 grid grid-cols-4 gap-2">
              {gallery.slice(0, 4).map((url, idx) => (
                <button
                  key={`${url}-${idx}`}
                  type="button"
                  onClick={() => setSelectedImg(url)}
                  className={`aspect-square overflow-hidden rounded-xl border-2 transition ${
                    selectedImg === url ? 'border-[#EE4D2D]' : 'border-slate-200 hover:border-slate-400'
                  }`}
                >
                  <img src={url} alt={`Thumb ${idx}`} className="h-full w-full object-cover" />
                </button>
              ))}
            </div>
          </div>

          {/* Right Info & 4-Tier Pricing */}
          <div className="flex flex-col md:col-span-7">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded bg-[#EE4D2D] px-2 py-0.5 font-bold uppercase text-white">Mall</span>
              <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-slate-700">SKU: {product.skuCode}</span>
              <Link to={`/shops/${product.shopId}`} className="inline-flex items-center gap-1 font-semibold text-blue-600 hover:underline">
                <Store className="h-3.5 w-3.5" /> {product.shopName}
              </Link>
            </div>

            <h1 className="mt-3 text-2xl font-extrabold text-slate-900">{product.name}</h1>

            <div className="mt-4 rounded-xl bg-orange-50/80 p-4">
              <div className="flex items-baseline gap-3">
                <span className="text-3xl font-extrabold text-[#EE4D2D]">
                  {liveUnitPrice.toLocaleString('vi-VN')}đ
                </span>
                <span className="text-sm text-slate-500">/{product.unit}</span>
                {liveUnitPrice < product.basePrice && (
                  <span className="text-sm text-slate-400 line-through">
                    {product.basePrice.toLocaleString('vi-VN')}đ
                  </span>
                )}
              </div>
              <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-600">
                <span className="inline-flex items-center gap-1">
                  <ShieldCheck className="h-4 w-4 text-emerald-600" /> Thuế VAT: {(Number(product.vatRate || 0.1) * 100).toFixed(0)}%
                </span>
                <span className="inline-flex items-center gap-1">
                  <CheckCircle2 className="h-4 w-4 text-blue-600" /> Tồn kho khả dụng: <strong>{product.availableQty}</strong> {product.unit}
                </span>
              </div>
            </div>

            {/* 4-Tier Pricing Table */}
            {Array.isArray(product.tieredPrices) && product.tieredPrices.length > 0 && (
              <div className="mt-5">
                <h3 className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700">
                  <Layers className="h-4 w-4 text-blue-600" /> Bảng Giá Sỉ Theo Sản Lượng
                </h3>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {product.tieredPrices.map((tier: any, idx: number) => (
                    <div
                      key={idx}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-xs"
                    >
                      <div className="font-semibold text-slate-700">
                        Từ {tier.min_qty} {tier.max_qty ? `- ${tier.max_qty}` : '+'} {product.unit}
                      </div>
                      <div className="mt-1 text-sm font-extrabold text-[#EE4D2D]">
                        {Number(tier.unit_price).toLocaleString('vi-VN')}đ
                      </div>
                      <div className="text-[11px] text-emerald-700">Giảm {tier.discount_pct}%</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Quantity & CTA */}
            <div className="mt-6 flex flex-wrap items-center gap-4 border-t border-slate-100 pt-5">
              <div>
                <label className="block text-[11px] font-semibold text-slate-500">
                  Số lượng (MOQ: {minQty}, bước nhảy: {step})
                </label>
                <div className="mt-1 flex items-center overflow-hidden rounded-xl border border-slate-300">
                  <button
                    type="button"
                    onClick={() => setQty((q) => Math.max(minQty, q - step))}
                    className="px-3 py-2 text-sm font-bold hover:bg-slate-100"
                  >
                    -
                  </button>
                  <input
                    type="number"
                    min={minQty}
                    max={Math.max(minQty, Number(product.availableQty || minQty))}
                    step={step}
                    value={qty}
                    onChange={(e) => setQty(Math.max(minQty, Number(e.target.value) || minQty))}
                    className="w-20 text-center text-sm font-bold outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setQty((q) => q + step)}
                    className="px-3 py-2 text-sm font-bold hover:bg-slate-100"
                  >
                    +
                  </button>
                </div>
              </div>

              <div className="flex-1 text-right">
                <div className="text-xs text-slate-500">Tạm tính chưa VAT</div>
                <div className="text-xl font-extrabold text-slate-900">
                  {(liveUnitPrice * qty).toLocaleString('vi-VN')}đ
                </div>
              </div>
            </div>

            <div className="mt-5 flex flex-wrap gap-3">
              <button
                type="button"
                disabled={product.availableQty <= 0}
                onClick={handleOrder}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-[#EE4D2D] px-6 py-3 text-sm font-bold text-white shadow hover:bg-orange-600 disabled:opacity-40"
              >
                <ShoppingCart className="h-4 w-4" /> Đặt Mua / Tạo Đơn B2B
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
