import React, { useEffect, useState } from 'react';
import { Warehouse, Save } from 'lucide-react';
import { apiRequest } from '../services/httpClient';
import { useAuthStore } from '../stores/authStore';
import { SkeletonLoader } from '../components/ui/SkeletonLoader';

export const SellerInventoryPage: React.FC = () => {
  const authUser = useAuthStore((s) => s.authUser);
  const activeUser = useAuthStore((s) => s.activeUser);
  const shopId = authUser?.shopId || activeUser?.shop_id || '';

  const [rows, setRows] = useState<any[]>([]);
  const [draftQty, setDraftQty] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadInventory = async () => {
    if (!shopId) {
      setRows([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await apiRequest<{ inventory: any[] }>(`/api/v1/shops/${encodeURIComponent(shopId)}/inventory`);
      const items = res.inventory || [];
      setRows(items);
      const map: Record<string, number> = {};
      for (const r of items) {
        map[`${r.skuCode}#${r.warehouseId}`] = r.availableQty;
      }
      setDraftQty(map);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInventory();
  }, [shopId]);

  const handleSaveRow = async (r: any) => {
    if (!shopId) {
      setError('Tài khoản hiện tại chưa được gắn với gian hàng Shop.');
      return;
    }
    const key = `${r.skuCode}#${r.warehouseId}`;
    const nextQty = Number(draftQty[key] ?? r.availableQty);
    setMsg(null);
    setError(null);
    try {
      await apiRequest(`/api/v1/shops/${encodeURIComponent(shopId)}/inventory/${encodeURIComponent(r.skuCode)}`, {
        method: 'PUT',
        body: JSON.stringify({
          warehouseId: r.warehouseId,
          availableQty: nextQty,
        }),
      });
      setMsg(`Đã cập nhật tồn kho ${r.skuCode} (${r.warehouseId}) thành ${nextQty}.`);
      loadInventory();
    } catch (err: any) {
      setError(err?.message || 'Cập nhật tồn kho thất bại.');
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <div className="mb-6">
        <h1 className="flex items-center gap-2 text-2xl font-extrabold text-slate-900">
          <Warehouse className="h-6 w-6 text-blue-600" /> Seller Center — Quản lý Tồn kho ({shopId})
        </h1>
        <p className="text-xs text-slate-500">Theo dõi available_qty, locked_qty (đang giữ cho Saga) và Optimistic Locking version</p>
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
                <th className="px-4 py-3">Tên sản phẩm</th>
                <th className="px-4 py-3">Kho</th>
                <th className="px-4 py-3">Đang khóa (Saga)</th>
                <th className="px-4 py-3">Version</th>
                <th className="px-4 py-3">Tồn khả dụng</th>
                <th className="px-4 py-3 text-right">Cập nhật</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r) => {
                const key = `${r.skuCode}#${r.warehouseId}`;
                return (
                  <tr key={key}>
                    <td className="px-4 py-3 font-mono text-xs font-bold text-slate-700">{r.skuCode}</td>
                    <td className="px-4 py-3 text-slate-800">{r.productName}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{r.warehouseId}</td>
                    <td className="px-4 py-3 font-semibold text-amber-700">{r.lockedQty}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-500">v{r.version}</td>
                    <td className="px-4 py-3">
                      <input
                        type="number"
                        min={0}
                        value={draftQty[key] ?? r.availableQty}
                        onChange={(e) => setDraftQty({ ...draftQty, [key]: Number(e.target.value) })}
                        className="w-24 rounded-lg border border-slate-300 px-2.5 py-1 text-sm font-bold"
                      />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleSaveRow(r)}
                        className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-blue-700"
                      >
                        <Save className="h-3.5 w-3.5" /> Lưu
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
