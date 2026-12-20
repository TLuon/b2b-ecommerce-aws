import React, { useEffect, useState } from 'react';
import { Clock, Flame, PackagePlus, Search, ShoppingCart, Sparkles, Zap } from 'lucide-react';
import { CopilotWidget } from '../../components/ecosystem/CopilotWidget';
import { formatVnd, StatusBadge } from '../../components/layout/StatusBadge';
import {
  CrossShopBundle,
  ecosystemApi,
  FlashSaleCampaign,
} from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';
import { useCartStore } from '../../stores/cartStore';

function formatCountdown(sec: number): string {
  const s = Math.max(0, sec);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const rem = s % 60;
  return [h, m, rem].map((v) => String(v).padStart(2, '0')).join(':');
}

export const FlashSaleHomePage: React.FC = () => {
  const activeUser = useAuthStore((s) => s.activeUser);
  const requireAuthOrRun = useAuthStore((s) => s.requireAuthOrRun);
  const addItems = useCartStore((s) => s.addItems);

  const [campaigns, setCampaigns] = useState<FlashSaleCampaign[]>([]);
  const [cacheMode, setCacheMode] = useState('memory');
  const [claimMsg, setClaimMsg] = useState<string | null>(null);
  const [claimErr, setClaimErr] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState('Setup phòng in ấn và giấy tờ');
  const [searchResults, setSearchResults] = useState<
    Array<{
      skuCode: string;
      shopId: string;
      categoryId: string;
      name: string;
      unit: string;
      moq: number;
      basePrice: number;
      stockQty: number;
      relevanceScore: number;
    }>
  >([]);
  const [bundles, setBundles] = useState<CrossShopBundle[]>([]);
  const [forYou, setForYou] = useState<
    Array<{
      skuCode: string;
      shopId: string;
      name: string;
      basePrice: number;
      moq: number;
      reason: string;
    }>
  >([]);

  const loadPageData = async () => {
    try {
      const [fs, bnd, rec] = await Promise.all([
        ecosystemApi.getActiveFlashSales(),
        ecosystemApi.getFrequentlyBoughtTogether(),
        ecosystemApi.getRecommendationsForYou(),
      ]);
      setCampaigns(fs.campaigns);
      setCacheMode(fs.cacheMode);
      setBundles(bnd.bundles);
      setForYou(rec.recommendations);
    } catch {
      // ignore bootstrap error
    }
  };

  useEffect(() => {
    loadPageData();
  }, [activeUser?.user_id]);

  // Live 1-second countdown timer
  useEffect(() => {
    const timer = window.setInterval(() => {
      setCampaigns((prev) =>
        prev.map((c) => ({ ...c, countdownSeconds: Math.max(0, c.countdownSeconds - 1) })),
      );
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const handleClaimFlashSale = (c: FlashSaleCampaign) => {
    requireAuthOrRun(async () => {
      setClaimMsg(null);
      setClaimErr(null);
      try {
        const res = await ecosystemApi.claimFlashSale(c.campaignId, c.skuCode, 1);
        addItems(
          [
            {
              shopId: c.shopId,
              skuCode: c.skuCode,
              name: c.productName,
              qty: 1,
              unitPrice: c.flashPrice,
            },
          ],
          `Flash Sale (${res.latencyMs}ms @ ${res.cacheMode})`,
        );
        setClaimMsg(
          `Giữ suất Flash Sale ${c.skuCode} thành công (${res.latencyMs}ms tại tầng ${res.cacheMode}). Còn lại: ${res.remainingQty}/${c.totalQuota}.`,
        );
        await loadPageData();
      } catch (err) {
        setClaimErr(err instanceof Error ? err.message : 'Săn Flash Sale thất bại');
      }
    });
  };

  const handleAiSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    try {
      const data = await ecosystemApi.aiSearch(searchQuery.trim());
      setSearchResults(data.results);
    } catch {
      setSearchResults([]);
    }
  };

  return (
    <div className="space-y-6">
      {/* AI Semantic Search Bar */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <form onSubmit={handleAiSearch} className="flex flex-col gap-2 sm:flex-row">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm kiếm ngữ nghĩa AI (vd: Setup phòng in ấn và giấy tờ, đồ bảo hộ kho)..."
              className="w-full rounded-lg border border-slate-300 pl-10 pr-4 py-2 text-sm focus:border-orange-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-orange-600 px-5 py-2 text-sm font-semibold text-white hover:bg-orange-700"
          >
            <Sparkles className="h-4 w-4" />
            Tìm Kiếm AI
          </button>
        </form>

        {searchResults.length > 0 && (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {searchResults.map((item) => (
              <div
                key={item.skuCode}
                className="flex flex-col justify-between rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-orange-700">{item.skuCode}</span>
                    <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700">
                      Match {item.relevanceScore}%
                    </span>
                  </div>
                  <p className="mt-1 font-semibold text-slate-900">{item.name}</p>
                  <p className="mt-0.5 text-slate-500">
                    {item.shopId} · MOQ: {item.moq} {item.unit} · Tồn: {item.stockQty}
                  </p>
                </div>
                <div className="mt-3 flex items-center justify-between">
                  <span className="text-sm font-bold text-orange-600">{formatVnd(item.basePrice)}</span>
                  <button
                    type="button"
                    onClick={() =>
                      requireAuthOrRun(() =>
                        addItems(
                          [
                            {
                              shopId: item.shopId,
                              skuCode: item.skuCode,
                              name: item.name,
                              qty: item.moq,
                              unitPrice: item.basePrice,
                            },
                          ],
                          'Tìm kiếm AI',
                        ),
                      )
                    }
                    className="inline-flex items-center gap-1 rounded bg-slate-900 px-2.5 py-1 font-semibold text-white hover:bg-slate-800"
                  >
                    <ShoppingCart className="h-3 w-3" />+{item.moq}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* AI Procurement Copilot */}
      <CopilotWidget />

      {/* Flash Sale Golden Hour Banner */}
      <section className="rounded-xl border border-orange-200 bg-gradient-to-r from-orange-600 to-rose-600 p-5 text-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Flame className="h-6 w-6 text-yellow-300" />
            <div>
              <h2 className="text-lg font-bold">Flash Sale Giờ Vàng B2B</h2>
              <p className="text-xs text-orange-100">
                Xử lý tranh chấp quota nguyên tử tại RAM ({cacheMode}) — từ chối hết hàng &lt; 2ms
              </p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold">
            <Zap className="h-3.5 w-3.5 text-yellow-300" />
            High-Concurrency Lock
          </span>
        </div>

        {claimMsg && (
          <div className="mt-3 rounded-lg bg-emerald-900/50 px-3 py-2 text-xs font-medium text-emerald-100">
            {claimMsg}
          </div>
        )}
        {claimErr && (
          <div className="mt-3 rounded-lg bg-black/30 px-3 py-2 text-xs font-medium text-yellow-200">
            {claimErr}
          </div>
        )}

        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {campaigns.map((c) => {
            const pct = c.totalQuota > 0 ? Math.round((c.remainingQty / c.totalQuota) * 100) : 0;
            return (
              <div key={c.campaignId} className="rounded-xl bg-white p-4 text-slate-900 shadow">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-[11px] font-semibold text-orange-600">{c.shopId}</span>
                    <h3 className="font-bold text-slate-900">{c.productName}</h3>
                  </div>
                  <StatusBadge status={c.status} />
                </div>

                <div className="mt-3 flex items-baseline gap-2">
                  <span className="text-xl font-extrabold text-rose-600">{formatVnd(c.flashPrice)}</span>
                  <span className="text-xs text-slate-400 line-through">{formatVnd(c.originalPrice)}</span>
                  <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[11px] font-bold text-rose-700">
                    -{c.discountPct}%
                  </span>
                </div>

                <div className="mt-3 space-y-1.5">
                  <div className="flex items-center justify-between text-xs text-slate-600">
                    <span className="inline-flex items-center gap-1 font-medium">
                      <Clock className="h-3.5 w-3.5 text-orange-600" />
                      Còn lại: {formatCountdown(c.countdownSeconds)}
                    </span>
                    <span className="font-semibold">
                      Còn {c.remainingQty}/{c.totalQuota} suất
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full bg-orange-500 transition-all" style={{ width: `${pct}%` }} />
                  </div>
                </div>

                <button
                  type="button"
                  disabled={c.remainingQty <= 0}
                  onClick={() => handleClaimFlashSale(c)}
                  className="mt-4 w-full rounded-lg bg-orange-600 py-2 text-xs font-bold text-white hover:bg-orange-700 disabled:bg-slate-300"
                >
                  {c.remainingQty <= 0 ? 'Đã hết suất (422 Sold Out)' : 'Săn Ngay 1 Suất Flash Sale'}
                </button>
              </div>
            );
          })}
        </div>
      </section>

      {/* Cross-shop Bundles: Frequently Bought Together */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-bold text-slate-900">Thường Được Mua Cùng Nhau (Cross-Shop Bundles)</h2>
        <p className="text-xs text-slate-500">Combo liên kết nhiều cửa hàng trên sàn với ưu đãi riêng</p>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {bundles.map((b) => (
            <div key={b.bundleId} className="flex flex-col justify-between rounded-xl border border-slate-200 p-4">
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-indigo-700">{b.bundleId}</span>
                  <span className="rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                    {b.benefit}
                  </span>
                </div>
                <h3 className="mt-1 font-bold text-slate-900">{b.name}</h3>
                <ul className="mt-2 space-y-1 text-xs text-slate-600">
                  {b.items.map((i) => (
                    <li key={i.skuCode} className="flex justify-between">
                      <span>
                        {i.qty}x {i.name}
                      </span>
                      <span className="font-medium">{formatVnd(i.lineSubtotal)}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                <span className="text-sm font-bold text-orange-600">{formatVnd(b.estimatedSubtotal)}</span>
                <button
                  type="button"
                  onClick={() =>
                    requireAuthOrRun(() =>
                      addItems(
                        b.items.map((i) => ({
                          shopId: i.shopId,
                          skuCode: i.skuCode,
                          name: i.name,
                          qty: i.qty,
                          unitPrice: i.unitPrice,
                        })),
                        b.name,
                      ),
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  <PackagePlus className="h-3.5 w-3.5" />
                  Thêm Combo
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Personalized For You */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-base font-bold text-slate-900">Gợi Ý Dành Riêng Cho Doanh Nghiệp (CDP)</h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {forYou.map((r) => (
            <div key={r.skuCode} className="rounded-lg border border-slate-200 p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-indigo-700">{r.shopId}</span>
                <span className="font-mono text-slate-400">{r.skuCode}</span>
              </div>
              <p className="mt-1 font-bold text-slate-900">{r.name}</p>
              <p className="mt-1 text-[11px] text-slate-500">{r.reason}</p>
              <div className="mt-2 flex items-center justify-between">
                <span className="text-sm font-bold text-orange-600">{formatVnd(r.basePrice)}</span>
                <button
                  type="button"
                  onClick={() =>
                    requireAuthOrRun(() =>
                      addItems(
                        [{ shopId: r.shopId, skuCode: r.skuCode, name: r.name, qty: r.moq, unitPrice: r.basePrice }],
                        'Gợi ý CDP',
                      ),
                    )
                  }
                  className="rounded border border-slate-300 px-2 py-1 font-semibold hover:bg-slate-50"
                >
                  + Thêm {r.moq}
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
