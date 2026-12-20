import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Search, SlidersHorizontal } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { useAuthStore } from '../stores/authStore';
import { ProductCard, ProductCardItem } from '../components/ui/ProductCard';
import { PaginationBar } from '../components/ui/PaginationBar';
import { EmptyState } from '../components/ui/EmptyState';
import { SkeletonLoader } from '../components/ui/SkeletonLoader';
import { requireAuthOrRun } from '../utils/authGuard';

export const CatalogPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeUser = useAuthStore((s) => s.activeUser);

  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [category, setCategory] = useState(searchParams.get('category') || '');
  const [sortBy, setSortBy] = useState(searchParams.get('sortBy') || 'default');
  const [page, setPage] = useState(Number(searchParams.get('page') || 1));

  useEffect(() => {
    setSearch(searchParams.get('search') || '');
    setCategory(searchParams.get('category') || '');
    setSortBy(searchParams.get('sortBy') || 'default');
    setPage(Number(searchParams.get('page') || 1));
  }, [searchParams]);

  const [products, setProducts] = useState<ProductCardItem[]>([]);
  const [pagination, setPagination] = useState({ page: 1, pageSize: 8, total: 0, totalPages: 1 });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      setLoading(true);
      try {
        const params = new URLSearchParams();
        params.set('page', String(page));
        params.set('pageSize', '8');
        params.set('sortBy', sortBy);
        if (search.trim()) params.set('search', search.trim());
        if (category) params.set('categoryId', category);
        if (activeUser?.company_id) params.set('companyId', activeUser.company_id);

        const data = await apiRequest<{
          items: ProductCardItem[];
          pagination: { page: number; pageSize: number; total: number; totalPages: number };
        }>(`/api/v1/products?${params.toString()}`);

        if (!mounted) return;
        setProducts(data.items || []);
        setPagination(data.pagination || { page: 1, pageSize: 8, total: 0, totalPages: 1 });
      } catch {
        if (mounted) setProducts([]);
      } finally {
        if (mounted) setLoading(false);
      }
    };
    load();
    return () => {
      mounted = false;
    };
  }, [page, sortBy, category, search, activeUser?.company_id]);

  const applyFilter = (
    nextPage = 1,
    overrides?: { search?: string; category?: string; sortBy?: string },
  ) => {
    const nextSearch = overrides?.search ?? search;
    const nextCategory = overrides?.category ?? category;
    const nextSortBy = overrides?.sortBy ?? sortBy;
    setPage(nextPage);
    const nextParams: Record<string, string> = {};
    if (nextSearch.trim()) nextParams.search = nextSearch.trim();
    if (nextCategory) nextParams.category = nextCategory;
    if (nextSortBy !== 'default') nextParams.sortBy = nextSortBy;
    if (nextPage > 1) nextParams.page = String(nextPage);
    setSearchParams(nextParams);
  };

  return (
    <div>
      <div className="mx-auto max-w-7xl py-2">
        <div className="mb-6 flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm md:flex-row md:items-center md:justify-between">
          <div>
            <h1 className="text-2xl font-extrabold text-slate-900">Danh Mục Sản Phẩm B2B</h1>
            <p className="text-xs text-slate-500">Chỉ hiển thị SKU đã được Admin duyệt và thuộc Shop đang hoạt động</p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center rounded-xl border border-slate-300 bg-slate-50 px-3 py-2">
              <Search className="mr-2 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Tìm tên hoặc mã SKU..."
                className="w-48 bg-transparent text-sm outline-none"
              />
            </div>

            <select
              value={category}
              onChange={(e) => {
                const nextCategory = e.target.value;
                setCategory(nextCategory);
                applyFilter(1, { category: nextCategory });
              }}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 outline-none"
            >
              <option value="">Tất cả danh mục</option>
              <option value="STATIONERY">Văn phòng phẩm</option>
              <option value="PRINTING">In ấn & Máy móc</option>
              <option value="FURNITURE">Nội thất & Bảo hộ</option>
            </select>

            <div className="flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm">
              <SlidersHorizontal className="h-4 w-4 text-slate-400" />
              <select
                value={sortBy}
                onChange={(e) => {
                  setSortBy(e.target.value);
                  setPage(1);
                }}
                className="bg-transparent text-sm text-slate-700 outline-none"
              >
                <option value="default">Mặc định</option>
                <option value="price_asc">Giá tăng dần</option>
                <option value="price_desc">Giá giảm dần</option>
                <option value="newest">Mới nhất</option>
              </select>
            </div>
          </div>
        </div>

        {loading ? (
          <SkeletonLoader count={8} variant="product" />
        ) : products.length === 0 ? (
          <EmptyState
            title="Không tìm thấy sản phẩm phù hợp"
            description="Thử xóa bộ lọc tìm kiếm hoặc chọn danh mục khác."
            action={
              <button
                type="button"
                onClick={() => {
                  setSearch('');
                  setCategory('');
                  setSortBy('default');
                  setPage(1);
                }}
                className="rounded-xl bg-[#EE4D2D] px-4 py-2 text-xs font-bold text-white"
              >
                Đặt lại bộ lọc
              </button>
            }
          />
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
              onPageChange={(next) => applyFilter(next)}
            />
          </>
        )}
      </div>
    </div>
  );
};
