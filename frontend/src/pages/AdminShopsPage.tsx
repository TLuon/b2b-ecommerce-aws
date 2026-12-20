import React, { useEffect, useState } from 'react';
import { ShieldCheck, CheckCircle2, XCircle, PauseCircle, PlayCircle } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { SkeletonLoader } from '../components/ui/SkeletonLoader';

export const AdminShopsPage: React.FC = () => {
  const [shops, setShops] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadShops = async () => {
    setLoading(true);
    try {
      const res = await apiRequest<{ shops: any[] }>('/api/v1/admin/shops');
      setShops(res.shops || []);
    } catch {
      setShops([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadShops();
  }, []);

  const handleReview = async (shopId: string, decision: 'APPROVE' | 'REJECT') => {
    setMsg(null);
    setError(null);
    try {
      const res = await apiRequest<{ message: string }>(`/api/v1/admin/shops/${encodeURIComponent(shopId)}/review`, {
        method: 'PATCH',
        body: JSON.stringify({ decision }),
      });
      setMsg(res.message);
      loadShops();
    } catch (err: any) {
      setError(err?.message || 'Không thể xử lý phê duyệt gian hàng.');
    }
  };

  const handleToggleStatus = async (shopId: string, nextStatus: 'ACTIVE' | 'SUSPENDED') => {
    setMsg(null);
    setError(null);
    try {
      const res = await apiRequest<{ message: string }>(`/api/v1/admin/shops/${encodeURIComponent(shopId)}`, {
        method: 'PATCH',
        body: JSON.stringify({ status: nextStatus }),
      });
      setMsg(res.message);
      loadShops();
    } catch (err: any) {
      setError(err?.message || 'Không thể cập nhật trạng thái gian hàng.');
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <div className="mb-6">
        <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-900">
          <ShieldCheck className="h-6 w-6 text-blue-600" /> Platform Admin — Duyệt & Quản lý Gian Hàng
        </h1>
        <p className="text-xs text-slate-500">
          Phê duyệt hồ sơ mở gian hàng mới và quản lý trạng thái hoạt động của các nhà cung cấp trên sàn
        </p>
      </div>

      {msg && (
        <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">
          {msg}
        </div>
      )}
      {error && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-semibold text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <SkeletonLoader count={4} variant="row" />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Mã Shop</th>
                <th className="px-4 py-3">Tên Gian hàng</th>
                <th className="px-4 py-3">MST</th>
                <th className="px-4 py-3">Trạng thái</th>
                <th className="px-4 py-3 text-right">Hành động</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shops.map((s) => (
                <tr key={s.shop_id}>
                  <td className="px-4 py-3 font-mono text-xs font-bold">{s.shop_id}</td>
                  <td className="px-4 py-3 font-semibold text-slate-800">{s.name || s.shop_name}</td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-500">{s.tax_code}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                        s.status === 'ACTIVE'
                          ? 'bg-emerald-100 text-emerald-800'
                          : s.status === 'PENDING_REVIEW' || s.status === 'PENDING_APPROVAL'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-rose-100 text-rose-800'
                      }`}
                    >
                      {s.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      {(s.status === 'PENDING_REVIEW' || s.status === 'PENDING_APPROVAL') && (
                        <>
                          <button
                            type="button"
                            onClick={() => handleReview(s.shop_id, 'APPROVE')}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-bold text-white"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" /> Duyệt
                          </button>
                          <button
                            type="button"
                            onClick={() => handleReview(s.shop_id, 'REJECT')}
                            className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-2.5 py-1 text-xs font-bold text-white"
                          >
                            <XCircle className="h-3.5 w-3.5" /> Từ chối
                          </button>
                        </>
                      )}
                      {s.status === 'ACTIVE' && (
                        <button
                          type="button"
                          onClick={() => handleToggleStatus(s.shop_id, 'SUSPENDED')}
                          className="inline-flex items-center gap-1 rounded-lg border border-amber-300 px-2.5 py-1 text-xs font-semibold text-amber-700"
                        >
                          <PauseCircle className="h-3.5 w-3.5" /> Tạm ngưng
                        </button>
                      )}
                      {s.status === 'SUSPENDED' && (
                        <button
                          type="button"
                          onClick={() => handleToggleStatus(s.shop_id, 'ACTIVE')}
                          className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 px-2.5 py-1 text-xs font-semibold text-emerald-700"
                        >
                          <PlayCircle className="h-3.5 w-3.5" /> Mở lại
                        </button>
                      )}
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
