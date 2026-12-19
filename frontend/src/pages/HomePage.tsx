import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Search, Zap, Store, ArrowRight, Sparkles, ShieldCheck } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { useAuthStore } from '../stores/authStore';
import { ProductCard, ProductCardItem } from '../components/ui/ProductCard';
import { ShopCard, ShopCardItem } from '../components/ui/ShopCard';
import { SkeletonLoader } from '../components/ui/SkeletonLoader';
import { Footer } from '../components/ui/Footer';
import { requireAuthOrRun } from '../utils/authGuard';

const BANNERS = [
  {
    img: '/static/uploads/campaigns/hero-main.webp',
    title: 'Siêu Hội Mua Sắm Doanh Nghiệp B2B',
    cta: 'Khám phá Danh mục',
    to: '/catalog',
  },
  {
    img: '/static/uploads/campaigns/flash-sale-banner.webp',
    title: 'Flash Sale Giờ Vàng — Giảm tới 20%',
    cta: 'Săn Flash Sale',
    to: '/flash-sales',
  },
  {
    img: '/static/uploads/campaigns/promo-combo.webp',
    title: 'Setup Văn Phòng Mới — Tiết Kiệm 15%',
    cta: 'Mở Gian Hàng',
    to: '/register-shop',
  },
];

const CATEGORIES = [
  { id: '', label: 'Tất cả danh mục' },
  { id: 'STATIONERY', label: 'Văn phòng phẩm' },
  { id: 'PRINTING', label: 'In ấn & Mực máy' },
  { id: 'FURNITURE', label: 'Nội thất & Bảo hộ' },
];

export const HomePage: React.FC = () => {
  const navigate = useNavigate();
  const activeUser = useAuthStore((s) => s.activeUser);
  const [bannerIdx, setBannerIdx] = useState(0);
  const [searchTerm, setSearchTerm] = useState('');
  const [shops, setShops] = useState<ShopCardItem[]>([]);
  const [products, setProducts] = useState<ProductCardItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const timer = setInterval(() => setBannerIdx((i) => (i + 1) % BANNERS.length), 5000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      setLoading(true);
      try {
        const compParam = activeUser?.company_id ? `&companyId=${encodeURIComponent(activeUser.company_id)}` : '';
        const [shopRes, prodRes] = await Promise.all([
          apiRequest<{ items: ShopCardItem[] }>('/api/v1/shops?pageSize=6'),
          apiRequest<{ items: ProductCardItem[] }>(`/api/v1/products?pageSize=8${compParam}`),
        ]);
        if (!mounted) return;
        setShops(shopRes.items || []);
        setProducts(prodRes.items || []);
      } catch {
        // ignore
      } finally {
        if (mounted) setLoading(false);
      }
    };
    load();
    return () => {
      mounted = false;
    };
  }, [activeUser?.company_id]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    navigate(`/catalog${searchTerm.trim() ? `?search=${encodeURIComponent(searchTerm.trim())}` : ''}`);
  };

  const handleAddToCart = (p: ProductCardItem) => {
    requireAuthOrRun(() => {
      navigate(`/products/${p.skuCode}`);
    });
  };

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Hero + Search Strip */}
      <section className="bg-gradient-to-b from-[#EE4D2D] to-orange-500 pb-10 pt-6 text-white">
        <div className="mx-auto max-w-7xl px-4">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-xs font-semibold">
                <ShieldCheck className="h-3.5 w-3.5" /> OfficeHub B2B Mall · Xuất VAT 100%
              </span>
              <h1 className="mt-2 text-2xl font-extrabold tracking-tight md:text-3xl">
                Cung ứng Văn phòng & Doanh nghiệp Chính hãng
              </h1>
            </div>

            <form onSubmit={handleSearch} className="flex w-full max-w-md overflow-hidden rounded-xl bg-white p-1 shadow-lg">
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Tìm SKU, giấy A4, mực in, ghế ergonomic..."
                className="flex-1 px-3 py-2 text-sm text-slate-800 outline-none"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#EE4D2D] px-4 py-2 text-sm font-bold text-white hover:bg-orange-600"
              >
                <Search className="h-4 w-4" /> Tìm
              </button>
            </form>
          </div>

          {/* Banner Carousel */}
          <div className="relative mt-6 overflow-hidden rounded-2xl border border-white/20 bg-slate-900 shadow-xl">
            <Link to={BANNERS[bannerIdx].to} className="block">
              <img
                src={BANNERS[bannerIdx].img}
                alt={BANNERS[bannerIdx].title}
                className="h-52 w-full object-cover md:h-72"
              />
            </Link>
            <div className="absolute bottom-3 left-1/2 flex -translate-x-1/2 gap-2">
              {BANNERS.map((b, idx) => (
                <button
                  key={b.title}
                  type="button"
                  onClick={() => setBannerIdx(idx)}
                  className={`h-2 rounded-full transition-all ${idx === bannerIdx ? 'w-7 bg-white' : 'w-2 bg-white/50'}`}
                />
              ))}
            </div>
          </div>

          {/* Category Quick Pills */}
          <div className="mt-5 flex flex-wrap items-center gap-2">
            {CATEGORIES.map((c) => (
              <Link
                key={c.id || 'all'}
                to={c.id ? `/catalog?category=${c.id}` : '/catalog'}
                className="rounded-full bg-white/15 px-4 py-1.5 text-xs font-semibold text-white backdrop-blur transition hover:bg-white hover:text-[#EE4D2D]"
              >
                {c.label}
              </Link>
            ))}
            <Link
              to="/register-shop"
              className="ml-auto inline-flex items-center gap-1.5 rounded-full bg-slate-900/80 px-4 py-1.5 text-xs font-bold text-amber-300 hover:bg-slate-900"
            >
              <Store className="h-3.5 w-3.5" /> Đăng ký mở Gian hàng
            </Link>
          </div>
        </div>
      </section>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl space-y-12 px-4 py-8">
        {/* Flash Sale Callout */}
        <section className="flex flex-col items-start justify-between gap-4 rounded-2xl border border-rose-200 bg-gradient-to-r from-rose-50 to-orange-50 p-5 md:flex-row md:items-center">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#EE4D2D] text-white shadow">
              <Zap className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-extrabold text-slate-900">FLASH SALE B2B GIỜ VÀNG</h2>
              <p className="text-xs text-slate-600">Chiết khấu sốc cho đơn hàng doanh nghiệp · Giữ hàng tự động qua Redis Lua</p>
            </div>
          </div>
          <Link
            to="/flash-sales"
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#EE4D2D] px-4 py-2.5 text-xs font-bold text-white shadow hover:bg-orange-600"
          >
            Xem Flash Sale <ArrowRight className="h-4 w-4" />
          </Link>
        </section>

        {/* Official Mall Shops */}
        <section>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-xl font-extrabold text-slate-900">
              <Store className="h-5 w-5 text-blue-600" /> Gian Hàng Chính Hãng (Official Mall)
            </h2>
            <Link to="/catalog" className="text-xs font-semibold text-[#EE4D2D] hover:underline">
              Xem tất cả sản phẩm →
            </Link>
          </div>
          {loading ? (
            <SkeletonLoader count={3} variant="shop" />
          ) : (
            <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
              {shops.map((shop) => (
                <ShopCard key={shop.shopId} shop={shop} />
              ))}
            </div>
          )}
        </section>

        {/* Featured Products */}
        <section>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-xl font-extrabold text-slate-900">
              <Sparkles className="h-5 w-5 text-[#EE4D2D]" /> Sản Phẩm Nổi Bật Giá Sỉ 4 Bậc
            </h2>
            <Link to="/catalog" className="inline-flex items-center gap-1 text-xs font-semibold text-[#EE4D2D] hover:underline">
              Khám phá thêm <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {loading ? (
            <SkeletonLoader count={8} variant="product" />
          ) : (
            <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
              {products.map((prod) => (
                <ProductCard key={prod.skuCode} product={prod} onAddToCart={handleAddToCart} />
              ))}
            </div>
          )}
        </section>
      </main>

      <Footer />
    </div>
  );
};
