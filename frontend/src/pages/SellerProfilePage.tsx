import React, { useEffect, useState } from 'react';
import { Store, Save } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { useAuthStore } from '../stores/authStore';
import { ImageUploader } from '../components/ui/ImageUploader';

export const SellerProfilePage: React.FC = () => {
  const authUser = useAuthStore((s) => s.authUser);
  const activeUser = useAuthStore((s) => s.activeUser);
  const shopId = authUser?.shopId || activeUser?.shop_id || '';

  const [form, setForm] = useState({
    name: '',
    category: 'Văn phòng phẩm',
    description: '',
    logoUrl: '',
    bannerUrl: '',
  });
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!shopId) return;
    apiRequest<{ shop: any }>(`/api/v1/shops/${encodeURIComponent(shopId)}/profile`)
      .then((res) => {
        const s = res.shop;
        setForm({
          name: s.name || '',
          category: s.category || 'Văn phòng phẩm',
          description: s.description || '',
          logoUrl: s.logoUrl || '',
          bannerUrl: s.bannerUrl || '',
        });
      })
      .catch(() => {});
  }, [shopId]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shopId) {
      setError('Tài khoản hiện tại chưa được gắn với gian hàng Shop.');
      return;
    }
    setSaving(true);
    setMsg(null);
    setError(null);
    try {
      await apiRequest(`/api/v1/shops/${encodeURIComponent(shopId)}/profile`, {
        method: 'PUT',
        body: JSON.stringify(form),
      });
      setMsg('Đã lưu thông tin thương hiệu Gian hàng thành công.');
    } catch (err: any) {
      setError(err?.message || 'Lưu hồ sơ gian hàng thất bại.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="flex items-center gap-2 text-xl font-extrabold text-slate-900">
          <Store className="h-5 w-5 text-[#EE4D2D]" /> Hồ sơ Thương hiệu Gian hàng ({shopId})
        </h1>

        {error && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-semibold text-rose-700">
            {error}
          </div>
        )}
        {msg && (
          <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">
            {msg}
          </div>
        )}

        <form onSubmit={handleSave} className="mt-5 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700">Tên hiển thị Gian hàng</label>
            <input
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Mô tả</label>
            <textarea
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <ImageUploader
              label="Logo Gian hàng"
              category="shops"
              value={form.logoUrl}
              onUploaded={(url) => setForm({ ...form, logoUrl: url })}
            />
            <ImageUploader
              label="Banner Gian hàng"
              category="shops"
              value={form.bannerUrl}
              onUploaded={(url) => setForm({ ...form, bannerUrl: url })}
            />
          </div>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#EE4D2D] px-5 py-2.5 text-sm font-bold text-white shadow hover:bg-orange-600"
          >
            <Save className="h-4 w-4" /> {saving ? 'Đang lưu...' : 'Lưu Hồ Sơ Gian Hàng'}
          </button>
        </form>
      </div>
    </div>
  );
};
