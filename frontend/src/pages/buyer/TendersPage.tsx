import React, { useEffect, useState } from 'react';
import { Award, Gavel, PlusCircle } from 'lucide-react';
import { formatVnd, StatusBadge } from '../../components/layout/StatusBadge';
import { ecosystemApi, TenderBidItem, TenderItem } from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';

export const TendersPage: React.FC = () => {
  const activeUser = useAuthStore((s) => s.activeUser);
  const [tenders, setTenders] = useState<TenderItem[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [detail, setDetail] = useState<{ tender: TenderItem; bids: TenderBidItem[] } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const [title, setTitle] = useState('Cung cấp 200 thùng giấy A4 Double A cho chi nhánh mới');
  const [category, setCategory] = useState('STATIONERY');
  const [targetQty, setTargetQty] = useState(200);
  const [maxBudget, setMaxBudget] = useState(60_000_000);
  const [deliveryDeadline, setDeliveryDeadline] = useState('2027-03-15');
  const [requirements, setRequirements] = useState('Giấy 70gsm chính hãng, xuất hóa đơn GTGT đầy đủ');

  const loadTenders = async (focusId?: string) => {
    try {
      const data = await ecosystemApi.listTenders();
      setTenders(data.tenders);
      const idToLoad = focusId || selectedId || data.tenders[0]?.tender_id || '';
      if (idToLoad) {
        setSelectedId(idToLoad);
        const det = await ecosystemApi.getTenderDetail(idToLoad);
        setDetail(det);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadTenders();
  }, [activeUser?.user_id]);

  const handleSelectTender = async (id: string) => {
    setSelectedId(id);
    setMsg(null);
    setErr(null);
    try {
      const det = await ecosystemApi.getTenderDetail(id);
      setDetail(det);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Không tải được gói thầu');
    }
  };

  const handleCreateTender = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      const res = await ecosystemApi.createTender({
        title,
        category,
        targetQty: Number(targetQty),
        maxBudget: Number(maxBudget),
        deliveryDeadline,
        requirements,
      });
      setMsg(`${res.message} (Mã: ${res.tenderId})`);
      await loadTenders(res.tenderId);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Mở gói thầu thất bại');
    }
  };

  const handleAward = async (shopId: string) => {
    if (!detail) return;
    setMsg(null);
    setErr(null);
    try {
      const res = await ecosystemApi.awardTender(detail.tender.tender_id, shopId);
      setMsg(res.message);
      await loadTenders(detail.tender.tender_id);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Trao thầu thất bại');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Sàn Đấu Thầu Ngược B2B (Reverse Auction)</h1>
        <p className="text-xs text-slate-500">
          Doanh nghiệp đã duyệt KYB mở gói thầu lớn — các Shop cạnh tranh chào giá — Trao thầu tự sinh Đơn hàng
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          {msg}
        </div>
      )}
      {err && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-800">
          {err}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Open New Tender Form */}
        <form
          onSubmit={handleCreateTender}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <div className="flex items-center gap-2 font-bold text-slate-900">
            <PlusCircle className="h-4 w-4 text-orange-600" />
            <span>Mở Gói Thầu Mới</span>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-600">Tiêu đề gói thầu</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs font-medium text-slate-600">Ngành hàng</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs"
              >
                <option value="FURNITURE">FURNITURE</option>
                <option value="STATIONERY">STATIONERY</option>
                <option value="PRINTING">PRINTING</option>
                <option value="SAFETY">SAFETY</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600">Số lượng</label>
              <input
                type="number"
                min={1}
                value={targetQty}
                onChange={(e) => setTargetQty(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs font-medium text-slate-600">Ngân sách trần (đ)</label>
              <input
                type="number"
                min={100000}
                value={maxBudget}
                onChange={(e) => setMaxBudget(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600">Hạn giao hàng</label>
              <input
                type="date"
                value={deliveryDeadline}
                onChange={(e) => setDeliveryDeadline(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs"
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-600">Yêu cầu kỹ thuật</label>
            <textarea
              rows={2}
              value={requirements}
              onChange={(e) => setRequirements(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
          </div>
          <button
            type="submit"
            className="w-full rounded-lg bg-orange-600 py-2 text-xs font-semibold text-white hover:bg-orange-700"
          >
            Đăng Gói Thầu Công Khai
          </button>
        </form>

        {/* Tender List & Bid Comparison */}
        <div className="space-y-4 lg:col-span-2">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Gavel className="h-4 w-4 text-indigo-600" />
              Danh Sách Gói Thầu ({tenders.length})
            </h2>
            <div className="mt-3 space-y-2">
              {tenders.map((t) => (
                <button
                  key={t.tender_id}
                  type="button"
                  onClick={() => handleSelectTender(t.tender_id)}
                  className={`flex w-full items-center justify-between rounded-lg border p-3 text-left text-xs transition ${
                    selectedId === t.tender_id
                      ? 'border-orange-500 bg-orange-50/50'
                      : 'border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <div>
                    <span className="font-mono font-bold text-indigo-700">{t.tender_id}</span>
                    <p className="mt-0.5 font-semibold text-slate-900">{t.title}</p>
                    <p className="text-slate-500">
                      SL: {t.target_qty} · Trần: {formatVnd(t.max_budget)} · {t.bids_count} báo giá
                    </p>
                  </div>
                  <StatusBadge status={t.status} />
                </button>
              ))}
            </div>
          </div>

          {detail && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">
                    Bảng So Sánh Hồ Sơ Chào Giá — {detail.tender.tender_id}
                  </h3>
                  <p className="text-xs text-slate-500">{detail.tender.requirements}</p>
                </div>
                {detail.tender.awarded_order_id && (
                  <span className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
                    Đơn hàng đã tạo: {detail.tender.awarded_order_id}
                  </span>
                )}
              </div>

              {detail.bids.length === 0 ? (
                <p className="py-6 text-center text-xs text-slate-400">
                  Chưa có Shop nào nộp giá chào cho gói thầu này.
                </p>
              ) : (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                      <tr>
                        <th className="px-3 py-2">Cửa hàng</th>
                        <th className="px-3 py-2 text-right">Đơn giá</th>
                        <th className="px-3 py-2 text-right">Tổng chào thầu</th>
                        <th className="px-3 py-2 text-center">Bảo hành</th>
                        <th className="px-3 py-2 text-center">Giao hàng</th>
                        <th className="px-3 py-2">Trạng thái</th>
                        <th className="px-3 py-2 text-right">Thao tác</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {detail.bids.map((b) => (
                        <tr key={b.bid_id}>
                          <td className="px-3 py-2 font-semibold">
                            {b.shop_name} <span className="block text-[10px] text-slate-400">{b.shop_id}</span>
                          </td>
                          <td className="px-3 py-2 text-right">{formatVnd(b.bid_unit_price)}</td>
                          <td className="px-3 py-2 text-right font-bold text-orange-600">
                            {formatVnd(b.total_bid_amount)}
                          </td>
                          <td className="px-3 py-2 text-center">{b.warranty_months} tháng</td>
                          <td className="px-3 py-2 text-center">{b.delivery_days} ngày</td>
                          <td className="px-3 py-2">
                            <StatusBadge status={b.status} />
                          </td>
                          <td className="px-3 py-2 text-right">
                            {detail.tender.status === 'OPEN_BIDDING' &&
                              activeUser?.company_id === detail.tender.creator_company_id && (
                                <button
                                  type="button"
                                  onClick={() => handleAward(b.shop_id)}
                                  className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 font-semibold text-white hover:bg-emerald-700"
                                >
                                  <Award className="h-3.5 w-3.5" />
                                  Trao Thầu
                                </button>
                              )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
