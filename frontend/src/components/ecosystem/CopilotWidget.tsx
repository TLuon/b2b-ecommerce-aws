import React, { useState } from 'react';
import { Bot, CheckCircle2, ShoppingCart, Sparkles } from 'lucide-react';
import { CopilotResponse, ecosystemApi } from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';
import { useCartStore } from '../../stores/cartStore';
import { formatVnd } from '../layout/StatusBadge';

export const CopilotWidget: React.FC = () => {
  const [prompt, setPrompt] = useState('Ngân sách 20 triệu mua đồ setup cho 15 nhân viên mới');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CopilotResponse | null>(null);
  const addItems = useCartStore((s) => s.addItems);
  const requireAuthOrRun = useAuthStore((s) => s.requireAuthOrRun);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const data = await ecosystemApi.runCopilot(prompt.trim());
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi AI Copilot');
    } finally {
      setLoading(false);
    }
  };

  const handleOneClickAdd = () => {
    if (!result) return;
    requireAuthOrRun(() => {
      addItems(
        result.recommendedItems.map((i) => ({
          shopId: i.shopId,
          skuCode: i.skuCode,
          name: i.name,
          qty: i.qty,
          unitPrice: i.unitPrice,
        })),
        'AI Procurement Copilot',
      );
    });
  };

  return (
    <section className="rounded-xl border border-indigo-200 bg-gradient-to-br from-indigo-50 via-white to-orange-50 p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <Bot className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-base font-bold text-slate-900">Trợ Lý Mua Sắm AI Procurement Copilot</h2>
            <p className="text-xs text-slate-500">
              Nhập ngân sách & nhu cầu — AI tự lên combo tối ưu từ 3 shop, đạt MOQ & gợi ý Voucher
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5 text-xs">
          {[
            'Ngân sách 20 triệu mua đồ setup cho 15 nhân viên mới',
            'Setup phòng in ấn và giấy tờ ngân sách 18 triệu',
            'Đồ bảo hộ kho vận 20 người ngân sách 5 triệu',
          ].map((preset) => (
            <button
              key={preset}
              type="button"
              onClick={() => setPrompt(preset)}
              className="rounded-full border border-indigo-200 bg-white px-2.5 py-1 text-indigo-700 hover:bg-indigo-50"
            >
              {preset.slice(0, 32)}...
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleRun} className="mt-3 flex flex-col gap-2 sm:flex-row">
        <input
          type="text"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Ví dụ: Ngân sách 20 triệu mua đồ setup cho 15 nhân viên mới"
          className="flex-1 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          <Sparkles className="h-4 w-4" />
          {loading ? 'Đang phân tích...' : 'Lên Combo Tối Ưu'}
        </button>
      </form>

      {error && (
        <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      {result && (
        <div className="mt-4 space-y-3 rounded-lg border border-indigo-100 bg-white p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-slate-700">{result.explanation}</p>
            <button
              type="button"
              onClick={handleOneClickAdd}
              className="inline-flex items-center gap-1.5 rounded-lg bg-orange-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-orange-700 shadow-sm"
            >
              <ShoppingCart className="h-4 w-4" />
              1-Click Thêm Toàn Bộ Vào Giỏ
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-3 py-2">Cửa hàng</th>
                  <th className="px-3 py-2">SKU</th>
                  <th className="px-3 py-2">Sản phẩm</th>
                  <th className="px-3 py-2 text-right">SL (MOQ)</th>
                  <th className="px-3 py-2 text-right">Đơn giá bậc</th>
                  <th className="px-3 py-2 text-right">Thành tiền (+VAT)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {result.recommendedItems.map((item) => (
                  <tr key={item.skuCode}>
                    <td className="px-3 py-2 font-medium text-indigo-700">{item.shopId}</td>
                    <td className="px-3 py-2 font-mono">{item.skuCode}</td>
                    <td className="px-3 py-2">{item.name}</td>
                    <td className="px-3 py-2 text-right">
                      {item.qty} <span className="text-slate-400">(&ge;{item.moq})</span>
                    </td>
                    <td className="px-3 py-2 text-right">
                      {formatVnd(item.unitPrice)}
                      {item.discountPct > 0 && (
                        <span className="ml-1 rounded bg-emerald-50 px-1 text-[10px] text-emerald-700">
                          -{item.discountPct}%
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2 text-right font-semibold">
                      {formatVnd(item.lineTotalWithVat)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              {result.suggestedVouchers.map((v) => (
                <span
                  key={`${v.scope}-${v.code}`}
                  className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 font-medium text-emerald-800"
                >
                  <CheckCircle2 className="h-3 w-3" />
                  Gợi ý mã {v.code}: tiết kiệm {formatVnd(v.estimatedSavings)}
                </span>
              ))}
            </div>
            <div className="text-right font-semibold text-slate-900">
              Tổng dự kiến (+VAT): <span className="text-orange-600">{formatVnd(result.estimatedTotal)}</span>{' '}
              <span className="text-slate-500 font-normal">
                (Dư ngân sách: {formatVnd(result.budgetRemaining)})
              </span>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
