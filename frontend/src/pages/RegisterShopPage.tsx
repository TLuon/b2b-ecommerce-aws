import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Store, CheckCircle2, ArrowRight } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { ImageUploader } from '../components/ui/ImageUploader';
import { Footer } from '../components/ui/Footer';

export const RegisterShopPage: React.FC = () => {
  const [name, setName] = useState('');
  const [taxCode, setTaxCode] = useState('');
  const [category, setCategory] = useState('Văn phòng phẩm');
  const [description, setDescription] = useState('');
  const [logoUrl, setLogoUrl] = useState('');
  const [bannerUrl, setBannerUrl] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [createdShop, setCreatedShop] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await apiRequest<{ shop: any; message: string }>('/api/v1/shops/register', {
        method: 'POST',
        body: JSON.stringify({
          name,
          taxCode,
          category,
          description,
          logoUrl: logoUrl || undefined,
          bannerUrl: bannerUrl || undefined,
          warehouses: ['WH-HCM'],
        }),
      });
      setCreatedShop(res.shop);
    } catch (err: any) {
      setError(err?.message || 'Đăng ký gian hàng thất bại.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="mx-auto max-w-3xl px-4 py-10">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm md:p-8">
          <div className="flex items-center gap-3 border-b border-slate-100 pb-4">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-orange-100 text-[#EE4D2D]">
              <Store className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-xl font-extrabold text-slate-900">Đăng Ký Mở Gian Hàng B2B</h1>
              <p className="text-xs text-slate-500">Hồ sơ mới sẽ ở trạng thái PENDING_REVIEW và chờ Platform Admin phê duyệt</p>
            </div>
          </div>

          {createdShop ? (
            <div className="mt-6 rounded-2xl border border-emerald-200 bg-emerald-50 p-6 text-center">
              <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
              <h2 className="mt-2 text-lg font-bold text-emerald-900">Gửi hồ sơ thành công!</h2>
              <p className="mt-1 text-sm text-emerald-800">
                Mã gian hàng: <strong className="font-mono">{createdShop.shop_id}</strong> · Trạng thái:{' '}
                <span className="rounded bg-amber-200 px-2 py-0.5 text-xs font-bold text-amber-900">
                  {createdShop.status}
                </span>
              </p>
              <div className="mt-5 flex flex-wrap justify-center gap-3">
                <Link
                  to="/admin/shops"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-bold text-white"
                >
                  Qua Admin Duyệt Shop <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/"
                  className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-bold text-slate-700"
                >
                  Về Trang chủ
                </Link>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-6 space-y-5">
              {error && (
                <div className="rounded-xl bg-rose-50 px-4 py-3 text-xs font-semibold text-rose-700">
                  {error}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold text-slate-700">Tên Gian Hàng / Doanh Nghiệp *</label>
                  <input
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="VD: Công ty TNHH Văn Phòng Thành Công"
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-[#EE4D2D]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700">Mã Số Thuế (MST) *</label>
                  <input
                    required
                    value={taxCode}
                    onChange={(e) => setTaxCode(e.target.value)}
                    placeholder="VD: 0312345678"
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-[#EE4D2D]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Ngành hàng chính</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none"
                >
                  <option value="Văn phòng phẩm">Văn phòng phẩm</option>
                  <option value="In ấn & Máy móc">In ấn & Máy móc</option>
                  <option value="Nội thất & Bảo hộ">Nội thất & Bảo hộ</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Mô tả giới thiệu Gian hàng</label>
                <textarea
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Chuyên cung cấp giấy in, thiết bị văn phòng chính hãng..."
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-[#EE4D2D]"
                />
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <ImageUploader
                  label="Logo Gian Hàng"
                  category="shops"
                  value={logoUrl}
                  onUploaded={setLogoUrl}
                />
                <ImageUploader
                  label="Banner Gian Hàng"
                  category="shops"
                  value={bannerUrl}
                  onUploaded={setBannerUrl}
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-xl bg-[#EE4D2D] py-3 text-sm font-bold text-white shadow hover:bg-orange-600 disabled:opacity-50"
              >
                {submitting ? 'Đang gửi hồ sơ...' : 'Gửi Hồ Sơ Đăng Ký Gian Hàng'}
              </button>
            </form>
          )}
        </div>
      </div>
      <Footer />
    </div>
  );
};
