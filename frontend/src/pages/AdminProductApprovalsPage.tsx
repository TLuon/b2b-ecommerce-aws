import React, { useEffect, useState } from 'react';
import { CheckSquare, CheckCircle2, XCircle } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { SkeletonLoader } from '../components/ui/SkeletonLoader';

export const AdminProductApprovalsPage: React.FC = () => {
  const [products, setProducts] = useState<any[]>([]);
  const [filter, setFilter] = useState<string>('ALL');
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadProducts = async () => {
    setLoading(true);
    try {
      const qs = filter !== 'ALL' ? `?approvalStatus=${encodeURIComponent(filter)}` : '';
      const res = await apiRequest<{ products: any[] }>(`/api/v1/admin/products${qs}`);
      setProducts(res.products || []);
    } catch {
      setProducts([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProducts();
  }, [filter]);

  const handleReview = async (skuCode: string, decision: 'APPROVE' | 'REJECT') => {
    setMsg(null);
    setError(null);
    try {
      const reason =
        decision === 'REJECT' ? window.prompt('Nhập lý do từ chối (tùy chọn):') || 'Không đạt tiêu chuẩn' : undefined;
      const res = await apiRequest<{ message: string }>(
        `/api/v1/admin/products/${encodeURIComponent(skuCode)}/review`,
        {
          method: 'PATCH',
          body: JSON.stringify({ decision, reason }),
        },
      );
      setMsg(res.message);
      loadProducts();
    } catch (err: any) {
      setError(err?.message || 'Không thể xử lý phê duyệt sản phẩm.');
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-900">
            <CheckSquare className="h-6 w-6 text-[#EE4D2D]" /> Platform Admin — Kiểm Duyệt Sản Phẩm
          </h1>
          <p className="text-xs text-slate-500">Duyệt sản phẩm mới trước khi hiển thị công khai và tự động xóa Redis Catalog Cache</p>
        </div>

        <div className="flex gap-2">
          {['ALL', 'PENDING_REVIEW', 'APPROVED', 'REJECTED'].map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setFilter(tab)}
              className={`rounded-xl px-3 py-1.5 text-xs font-bold ${
                filter === tab ? 'bg-[#EE4D2D] text-white' : 'border border-slate-300 bg-white text-slate-700'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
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

      {loading ? (
        <SkeletonLoader count={4} variant="row" />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">SKU</th>
                <th className="px-4 py-3">Sản phẩm</th>
                <th className="px-4 py-3">Gian hàng</th>
                <th className="px-4 py-3">Giá gốc</th>
                <th className="px-4 py-3">Trạng thái</th>
                <th className="px-4 py-3 text-right">Kiểm duyệt</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {products.map((p) => (
                <tr key={p.skuCode}>
                  <td className="px-4 py-3 font-mono text-xs font-bold">{p.skuCode}</td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2.5">
                      <img src={p.imageUrl} alt={p.name} className="h-9 w-9 rounded-lg object-cover" />
                      <span className="font-semibold text-slate-800">{p.name}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{p.shopName}</td>
                  <td className="px-4 py-3 font-semibold text-[#EE4D2D]">{Number(p.basePrice).toLocaleString('vi-VN')}đ</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                        p.approvalStatus === 'APPROVED'
                          ? 'bg-emerald-100 text-emerald-800'
                          : p.approvalStatus === 'PENDING_REVIEW'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-rose-100 text-rose-800'
                      }`}
                    >
                      {p.approvalStatus}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleReview(p.skuCode, 'APPROVE')}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-bold text-white"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" /> Duyệt
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReview(p.skuCode, 'REJECT')}
                        className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-2.5 py-1 text-xs font-bold text-white"
                      >
                        <XCircle className="h-3.5 w-3.5" /> Từ chối
                      </button>
                    </div>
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
