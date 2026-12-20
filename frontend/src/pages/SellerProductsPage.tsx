import React, { useEffect, useState } from 'react';
import { Package, Plus, Edit3, CheckCircle2, Clock, XCircle } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { useAuthStore } from '../stores/authStore';
import { ImageUploader } from '../components/ui/ImageUploader';
import { EmptyState } from '../components/ui/EmptyState';
import { SkeletonLoader } from '../components/ui/SkeletonLoader';

export const SellerProductsPage: React.FC = () => {
  const authUser = useAuthStore((s) => s.authUser);
  const activeUser = useAuthStore((s) => s.activeUser);
  const shopId = authUser?.shopId || activeUser?.shop_id || '';

  const [products, setProducts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [editingSku, setEditingSku] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    skuCode: '',
    name: '',
    unit: 'Thùng',
    categoryId: 'STATIONERY',
    basePrice: 150000,
    moq: 1,
    orderIncrement: 1,
    initialQty: 50,
    imageUrl: '',
    description: '',
  });

  const loadProducts = async () => {
    if (!shopId) {
      setProducts([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await apiRequest<{ products: any[] }>(`/api/v1/shops/${encodeURIComponent(shopId)}/products`);
      setProducts(res.products || []);
    } catch {
      setProducts([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProducts();
  }, [shopId]);

  const openCreate = () => {
    setEditingSku(null);
    setForm({
      skuCode: '',
      name: '',
      unit: 'Thùng',
      categoryId: 'STATIONERY',
      basePrice: 150000,
      moq: 1,
      orderIncrement: 1,
      initialQty: 50,
      imageUrl: '',
      description: '',
    });
    setShowForm(true);
  };

  const openEdit = (p: any) => {
    setEditingSku(p.skuCode);
    setForm({
      skuCode: p.skuCode,
      name: p.name,
      unit: p.unit,
      categoryId: p.categoryId || 'STATIONERY',
      basePrice: p.basePrice,
      moq: p.moq,
      orderIncrement: p.orderIncrement,
      initialQty: p.availableQty || 0,
      imageUrl: p.imageUrl || '',
      description: p.description || '',
    });
    setShowForm(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shopId) {
      setError('Tài khoản hiện tại chưa được gắn với gian hàng Shop.');
      return;
    }
    setMsg(null);
    setError(null);
    try {
      if (editingSku) {
        await apiRequest(`/api/v1/shops/${encodeURIComponent(shopId)}/products/${encodeURIComponent(editingSku)}`, {
          method: 'PUT',
          body: JSON.stringify({
            name: form.name,
            unit: form.unit,
            categoryId: form.categoryId,
            basePrice: Number(form.basePrice),
            moq: Number(form.moq),
            orderIncrement: Number(form.orderIncrement),
            imageUrl: form.imageUrl || undefined,
            description: form.description,
          }),
        });
        setMsg(`Đã cập nhật ${editingSku} (trạng thái chuyển về PENDING_REVIEW chờ Admin duyệt).`);
      } else {
        await apiRequest(`/api/v1/shops/${encodeURIComponent(shopId)}/products`, {
          method: 'POST',
          body: JSON.stringify({
            ...form,
            basePrice: Number(form.basePrice),
            moq: Number(form.moq),
            orderIncrement: Number(form.orderIncrement),
            initialQty: Number(form.initialQty),
          }),
        });
        setMsg(`Đã tạo SKU mới ${form.skuCode} ở trạng thái PENDING_REVIEW.`);
      }
      setShowForm(false);
      loadProducts();
    } catch (err: any) {
      setError(err?.message || 'Lưu sản phẩm thất bại.');
    }
  };

  const renderStatus = (status: string) => {
    if (status === 'APPROVED') {
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
          <CheckCircle2 className="h-3 w-3" /> Đã duyệt
        </span>
      );
    }
    if (status === 'REJECTED') {
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2.5 py-0.5 text-[11px] font-bold text-rose-800">
          <XCircle className="h-3 w-3" /> Bị từ chối
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-800">
        <Clock className="h-3 w-3" /> Chờ duyệt
      </span>
    );
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-900">
            <Package className="h-6 w-6 text-[#EE4D2D]" /> Seller Center — Quản lý Sản phẩm ({shopId})
          </h1>
          <p className="text-xs text-slate-500">Sản phẩm tạo mới hoặc chỉnh sửa sẽ ở trạng thái PENDING_REVIEW đến khi Admin duyệt</p>
        </div>
        <button
          type="button"
          onClick={openCreate}
          className="inline-flex items-center gap-1.5 rounded-xl bg-[#EE4D2D] px-4 py-2.5 text-xs font-bold text-white shadow hover:bg-orange-600"
        >
          <Plus className="h-4 w-4" /> Thêm Sản phẩm Mới
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-semibold text-rose-700">
          {error}
        </div>
      )}
      {msg && (
        <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">
          {msg}
        </div>
      )}

      {showForm && (
        <form onSubmit={handleSave} className="mb-8 space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">
            {editingSku ? `Chỉnh sửa SKU: ${editingSku}` : 'Đăng bán Sản phẩm Mới'}
          </h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">Mã SKU *</label>
              <input
                required
                disabled={!!editingSku}
                value={form.skuCode}
                onChange={(e) => setForm({ ...form, skuCode: e.target.value.toUpperCase() })}
                placeholder="VD: PAPER-A3-80"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
              />
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-700">Tên sản phẩm *</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Giá gốc (VND) *</label>
              <input
                type="number"
                required
                min={1000}
                value={form.basePrice}
                onChange={(e) => setForm({ ...form, basePrice: Number(e.target.value) })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">MOQ tối thiểu</label>
              <input
                type="number"
                min={1}
                value={form.moq}
                onChange={(e) => setForm({ ...form, moq: Number(e.target.value) })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            {!editingSku && (
              <div>
                <label className="block text-xs font-semibold text-slate-700">Tồn kho ban đầu</label>
                <input
                  type="number"
                  min={0}
                  value={form.initialQty}
                  onChange={(e) => setForm({ ...form, initialQty: Number(e.target.value) })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            )}
          </div>

          <ImageUploader
            label="Ảnh bìa sản phẩm"
            category="products"
            value={form.imageUrl}
            onUploaded={(url) => setForm({ ...form, imageUrl: url })}
          />

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-bold text-slate-700"
            >
              Hủy
            </button>
            <button
              type="submit"
              className="rounded-xl bg-[#EE4D2D] px-5 py-2 text-xs font-bold text-white"
            >
              Lưu & Gửi Duyệt
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <SkeletonLoader count={4} variant="row" />
      ) : products.length === 0 ? (
        <EmptyState title="Shop chưa có sản phẩm nào" />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Sản phẩm</th>
                <th className="px-4 py-3">SKU</th>
                <th className="px-4 py-3">Giá sỉ gốc</th>
                <th className="px-4 py-3">Kho</th>
                <th className="px-4 py-3">Trạng thái duyệt</th>
                <th className="px-4 py-3 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {products.map((p) => (
                <tr key={p.skuCode} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <img
                        src={p.imageUrl || '/static/uploads/products/A4-DD70/cover.webp'}
                        alt={p.name}
                        className="h-10 w-10 rounded-lg object-cover"
                      />
                      <span className="font-semibold text-slate-800">{p.name}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">{p.skuCode}</td>
                  <td className="px-4 py-3 font-semibold text-[#EE4D2D]">{Number(p.basePrice).toLocaleString('vi-VN')}đ</td>
                  <td className="px-4 py-3 text-slate-700">{p.availableQty}</td>
                  <td className="px-4 py-3">
                    {renderStatus(p.approvalStatus)}
                    {p.rejectionReason && (
                      <div className="mt-1 text-[11px] text-rose-600">Lý do: {p.rejectionReason}</div>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => openEdit(p)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                    >
                      <Edit3 className="h-3.5 w-3.5" /> Sửa
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
