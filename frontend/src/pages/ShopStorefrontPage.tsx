import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Store, Star, MapPin, MessageSquare, ArrowLeft } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { ProductCard, ProductCardItem } from '../components/ui/ProductCard';
import { PaginationBar } from '../components/ui/PaginationBar';
import { EmptyState } from '../components/ui/EmptyState';
import { SkeletonLoader } from '../components/ui/SkeletonLoader';
import { requireAuthOrRun } from '../utils/authGuard';

export const ShopStorefrontPage: React.FC = () => {
  const { shopId } = useParams<{ shopId: string }>();
  const navigate = useNavigate();
  const [shop, setShop] = useState<any>(null);
  const [products, setProducts] = useState<ProductCardItem[]>([]);
  const [pagination, setPagination] = useState({ page: 1, pageSize: 8, total: 0, totalPages: 1 });
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState('default');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      if (!shopId) return;
      setLoading(true);
      setError(null);
      try {
        const res = await apiRequest<{
          shop: any;
          products: ProductCardItem[];
          pagination: { page: number; pageSize: number; total: number; totalPages: number };
        }>(`/api/v1/shops/${encodeURIComponent(shopId)}?page=${page}&pageSize=8&sortBy=${sortBy}`);
        if (!mounted) return;
        setShop(res.shop);
        setProducts(res.products || []);
        setPagination(res.pagination || { page: 1, pageSize: 8, total: 0, totalPages: 1 });
      } catch (err: any) {
        if (mounted) setError(err?.message || 'Không tải được gian hàng.');
      } finally {
        if (mounted) setLoading(false);
      }
    };
    load();
    return () => {
      mounted = false;
    };
  }, [shopId, page, sortBy]);

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-8">
        <SkeletonLoader count={4} variant="product" />
      </div>
    );
  }

  if (error || !shop) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <EmptyState
          title="Không thể truy cập gian hàng"
          description={error || 'Gian hàng không tồn tại hoặc đang tạm ngưng hoạt động.'}
          action={
            <Link to="/" className="rounded-xl bg-[#EE4D2D] px-4 py-2 text-xs font-bold text-white">
              Về Trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="mx-auto max-w-7xl px-4 py-6">
        <Link to="/" className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900">
          <ArrowLeft className="h-4 w-4" /> Quay lại Sàn B2B
        </Link>

        {/* Shop Header Banner */}
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="h-44 w-full bg-slate-900 md:h-56">
            {shop.bannerUrl && (
              <img src={shop.bannerUrl} alt={shop.name} className="h-full w-full object-cover" />
            )}
          </div>
          <div className="flex flex-col gap-4 p-6 md:flex-row md:items-center md:justify-between">
            <div className="flex items-center gap-4">
              <div className="-mt-14 h-20 w-20 overflow-hidden rounded-2xl border-4 border-white bg-white shadow-lg">
                {shop.logoUrl ? (
                  <img src={shop.logoUrl} alt={shop.name} className="h-full w-full object-cover" />
                ) : (
                  <div className="flex h-full w-full items-center justify-center bg-blue-50 text-blue-600">
                    <Store className="h-8 w-8" />
                  </div>
                )}
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="text-xl font-extrabold text-slate-900">{shop.name}</h1>
                  <span className="rounded bg-[#EE4D2D] px-2 py-0.5 text-[10px] font-bold uppercase text-white">
                    Official Mall
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500">{shop.description}</p>
                <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1">
                    <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" /> {(shop.rating || 4.9).toFixed(1)} Đánh giá
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5 text-blue-600" /> Kho: {(shop.warehouses || ['WH-HCM']).join(', ')}
                  </span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() =>
                  requireAuthOrRun(() =>
                    window.dispatchEvent(
                      new CustomEvent('officehub:open-chat', {
                        detail: { shopId: shop.shop_id || shopId },
                      }),
                    ),
                  )
                }
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#EE4D2D] px-4 py-2 text-xs font-bold text-[#EE4D2D] hover:bg-orange-50"
              >
                <MessageSquare className="h-4 w-4" /> Chat với Shop
              </button>
              <select
                value={sortBy}
                onChange={(e) => {
                  setSortBy(e.target.value);
                  setPage(1);
                }}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700"
              >
                <option value="default">Sắp xếp mặc định</option>
                <option value="price_asc">Giá tăng dần</option>
                <option value="price_desc">Giá giảm dần</option>
              </select>
            </div>
          </div>
        </div>

        <h2 className="mt-8 mb-4 text-lg font-extrabold text-slate-900">
          Sản phẩm đang kinh doanh ({pagination.total})
        </h2>

        {products.length === 0 ? (
          <EmptyState title="Gian hàng chưa có sản phẩm nào được duyệt" />
        ) : (
          <>
            <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
              {products.map((prod) => (
                <ProductCard
                  key={prod.skuCode}
                  product={prod}
                  onAddToCart={(p) => requireAuthOrRun(() => navigate(`/products/${p.skuCode}`))}
                />
              ))}
            </div>
            <PaginationBar
              page={pagination.page}
              totalPages={pagination.totalPages}
              totalItems={pagination.total}
              pageSize={pagination.pageSize}
              onPageChange={setPage}
            />
          </>
        )}
      </div>
    </div>
  );
};
