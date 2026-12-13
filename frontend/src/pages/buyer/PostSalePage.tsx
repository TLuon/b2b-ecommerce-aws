import React, { useEffect, useState } from 'react';
import { MessageSquareWarning, Star } from 'lucide-react';
import { formatVnd, StatusBadge } from '../../components/layout/StatusBadge';
import { ecosystemApi, SupportTicketItem } from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';

export const PostSalePage: React.FC = () => {
  const activeUser = useAuthStore((s) => s.activeUser);
  const [tickets, setTickets] = useState<SupportTicketItem[]>([]);
  const [reviewsSku, setReviewsSku] = useState('A4-DD70');
  const [reviewsData, setReviewsData] = useState<{
    averageRating: number;
    reviewCount: number;
    reviews: Array<{ company_id: string; order_id: string; rating: number; comment: string }>;
  } | null>(null);

  // Review form
  const [revOrderId, setRevOrderId] = useState('O-20261129-0001');
  const [revRating, setRevRating] = useState(5);
  const [revComment, setRevComment] = useState('Chất lượng tốt, giao đúng hẹn và đầy đủ hóa đơn GTGT.');

  // Ticket form
  const [tckOrderId, setTckOrderId] = useState('O-20261129-0001');
  const [tckShopId, setTckShopId] = useState('SHOP-HOANGGIA');
  const [tckType, setTckType] = useState<'DISPUTE_COMPLAINT' | 'DAMAGED_GOODS' | 'MISSING_ITEMS' | 'OTHER'>(
    'DISPUTE_COMPLAINT',
  );
  const [tckDesc, setTckDesc] = useState('Giao thiếu phụ kiện hoặc hộp bị móp méo khi nhận hàng.');
  const [tckImg, setTckImg] = useState(
    'https://s3.ap-southeast-1.amazonaws.com/officehub-pod/DISPUTE-EVIDENCE.jpg',
  );
  const [tckAmount, setTckAmount] = useState(500_000);

  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const [tRes, rRes] = await Promise.all([
        ecosystemApi.getSupportTickets(),
        ecosystemApi.getProductReviews(reviewsSku),
      ]);
      setTickets(tRes.tickets);
      setReviewsData(rRes);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadData();
  }, [activeUser?.user_id, reviewsSku]);

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      const res = await ecosystemApi.createProductReview(revOrderId, {
        skuCode: reviewsSku,
        rating: revRating,
        comment: revComment,
      });
      setMsg(res.message);
      await loadData();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Gửi đánh giá thất bại');
    }
  };

  const handleSubmitTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      const res = await ecosystemApi.createSupportTicket(tckOrderId, {
        shopId: tckShopId,
        type: tckType,
        description: tckDesc,
        evidenceImageUrl: tckImg,
        requestedRefundAmount: Number(tckAmount),
      });
      setMsg(`${res.message} (Mã: ${res.ticketId})`);
      await loadData();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Gửi ticket khiếu nại thất bại');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Hậu Mãi, Đánh Giá 5 Sao & Ticket Khiếu Nại</h1>
        <p className="text-xs text-slate-500">
          Chấm điểm sản phẩm đã giao hoặc gửi khiếu nại kèm ảnh POD để Admin trọng tài hoàn tiền vào Ví sàn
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

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Product Reviews */}
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Star className="h-4 w-4 text-amber-500" />
              Đánh Giá Sản Phẩm (1–5 Sao)
            </h2>
            <select
              value={reviewsSku}
              onChange={(e) => setReviewsSku(e.target.value)}
              className="rounded border border-slate-300 px-2 py-1 text-xs"
            >
              <option value="A4-DD70">A4-DD70</option>
              <option value="CHAIR-ERGO">CHAIR-ERGO</option>
              <option value="PRN-HP404DN">PRN-HP404DN</option>
              <option value="TONER-HP78A">TONER-HP78A</option>
            </select>
          </div>

          {reviewsData && (
            <div className="rounded-lg bg-amber-50/70 p-3 text-xs">
              <span className="font-bold text-amber-800">
                Điểm trung bình {reviewsSku}: {reviewsData.averageRating} / 5.0 ★ ({reviewsData.reviewCount} lượt)
              </span>
              <div className="mt-2 space-y-1.5">
                {reviewsData.reviews.map((r, idx) => (
                  <div key={idx} className="rounded bg-white p-2 border border-amber-100">
                    <div className="flex justify-between font-semibold">
                      <span>{r.company_id} · Đơn {r.order_id}</span>
                      <span className="text-amber-600">{'★'.repeat(r.rating)}</span>
                    </div>
                    <p className="mt-0.5 text-slate-600">{r.comment}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          <form onSubmit={handleSubmitReview} className="space-y-2 border-t border-slate-100 pt-3 text-xs">
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                value={revOrderId}
                onChange={(e) => setRevOrderId(e.target.value)}
                placeholder="Mã đơn hàng đã giao"
                className="rounded border border-slate-300 px-2.5 py-1.5"
              />
              <select
                value={revRating}
                onChange={(e) => setRevRating(Number(e.target.value))}
                className="rounded border border-slate-300 px-2.5 py-1.5"
              >
                {[5, 4, 3, 2, 1].map((s) => (
                  <option key={s} value={s}>
                    {s} Sao
                  </option>
                ))}
              </select>
            </div>
            <textarea
              rows={2}
              value={revComment}
              onChange={(e) => setRevComment(e.target.value)}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
            <button
              type="submit"
              className="rounded-lg bg-amber-500 px-4 py-1.5 font-semibold text-white hover:bg-amber-600"
            >
              Gửi Đánh Giá
            </button>
          </form>
        </div>

        {/* Support Ticket Form */}
        <form
          onSubmit={handleSubmitTicket}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm text-xs"
        >
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <MessageSquareWarning className="h-4 w-4 text-rose-600" />
            Gửi Ticket Khiếu Nại & Yêu Cầu Hoàn Tiền Ví
          </h2>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="font-medium text-slate-600">Mã đơn hàng</label>
              <input
                type="text"
                value={tckOrderId}
                onChange={(e) => setTckOrderId(e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </div>
            <div>
              <label className="font-medium text-slate-600">Shop liên quan</label>
              <select
                value={tckShopId}
                onChange={(e) => setTckShopId(e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5"
              >
                <option value="SHOP-ANPHAT">SHOP-ANPHAT</option>
                <option value="SHOP-MINHLONG">SHOP-MINHLONG</option>
                <option value="SHOP-HOANGGIA">SHOP-HOANGGIA</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="font-medium text-slate-600">Loại khiếu nại</label>
              <select
                value={tckType}
                onChange={(e) => setTckType(e.target.value as typeof tckType)}
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5"
              >
                <option value="DISPUTE_COMPLAINT">DISPUTE_COMPLAINT</option>
                <option value="DAMAGED_GOODS">DAMAGED_GOODS</option>
                <option value="MISSING_ITEMS">MISSING_ITEMS</option>
                <option value="OTHER">OTHER</option>
              </select>
            </div>
            <div>
              <label className="font-medium text-slate-600">Tiền yêu cầu hoàn (đ)</label>
              <input
                type="number"
                min={0}
                value={tckAmount}
                onChange={(e) => setTckAmount(Number(e.target.value))}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
              />
            </div>
          </div>
          <div>
            <label className="font-medium text-slate-600">URL Ảnh bằng chứng</label>
            <input
              type="text"
              value={tckImg}
              onChange={(e) => setTckImg(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
          </div>
          <div>
            <label className="font-medium text-slate-600">Mô tả chi tiết lỗi</label>
            <textarea
              rows={2}
              value={tckDesc}
              onChange={(e) => setTckDesc(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
          </div>
          <button
            type="submit"
            className="w-full rounded-lg bg-rose-600 py-2 font-semibold text-white hover:bg-rose-700"
          >
            Gửi Ticket Khiếu Nại
          </button>
        </form>
      </div>

      {/* Ticket List */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-sm font-bold text-slate-900">Danh Sách Ticket Khiếu Nại ({tickets.length})</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Mã Ticket</th>
                <th className="px-3 py-2">Đơn / Shop</th>
                <th className="px-3 py-2">Mô tả & Giải trình</th>
                <th className="px-3 py-2 text-right">Yêu cầu / Đã duyệt</th>
                <th className="px-3 py-2">Trạng thái</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {tickets.map((t) => (
                <tr key={t.ticket_id}>
                  <td className="px-3 py-2 font-mono font-semibold">{t.ticket_id}</td>
                  <td className="px-3 py-2">
                    <span className="font-mono">{t.order_id}</span>
                    <span className="block text-slate-500">{t.shop_id}</span>
                  </td>
                  <td className="px-3 py-2">
                    <p>{t.description}</p>
                    {t.shop_response && (
                      <p className="mt-0.5 text-sky-700">Shop: {t.shop_response}</p>
                    )}
                    {t.admin_note && (
                      <p className="mt-0.5 text-emerald-700">Admin: {t.admin_note}</p>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <span>{formatVnd(t.requested_refund_amount)}</span>
                    {t.approved_refund_amount > 0 && (
                      <span className="block font-bold text-emerald-600">
                        +{formatVnd(t.approved_refund_amount)}
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    <StatusBadge status={t.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
