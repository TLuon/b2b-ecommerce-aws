import React, { useEffect, useState } from 'react';
import { Gavel, MessageSquare, Store, Ticket } from 'lucide-react';
import { formatVnd, StatusBadge } from '../../components/layout/StatusBadge';
import {
  ecosystemApi,
  SupportTicketItem,
  TenderItem,
  VoucherItem,
} from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';

export const SellerVouchersTendersPage: React.FC = () => {
  const activeUser = useAuthStore((s) => s.activeUser);
  const shopId = activeUser?.shop_id || 'SHOP-ANPHAT';

  const [vouchers, setVouchers] = useState<VoucherItem[]>([]);
  const [tenders, setTenders] = useState<TenderItem[]>([]);
  const [tickets, setTickets] = useState<SupportTicketItem[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  // Create shop voucher form
  const [code, setCode] = useState('ANPHAT88K');
  const [discountType, setDiscountType] = useState<'FIXED_AMOUNT' | 'PERCENT'>('FIXED_AMOUNT');
  const [discountValue, setDiscountValue] = useState(88_000);
  const [minOrderValue, setMinOrderValue] = useState(2_000_000);
  const [maxDiscountCap, setMaxDiscountCap] = useState(500_000);

  // Bid form
  const [bidTenderId, setBidTenderId] = useState('TND-2026-001');
  const [bidUnitPrice, setBidUnitPrice] = useState(2_350_000);
  const [totalBidAmount, setTotalBidAmount] = useState(705_000_000);
  const [warrantyMonths, setWarrantyMonths] = useState(36);
  const [deliveryDays, setDeliveryDays] = useState(7);
  const [bidNote, setBidNote] = useState('Hàng chính hãng sẵn kho, bảo hành tận nơi.');

  // Shop ticket response
  const [shopRespText, setShopRespText] = useState('Xác nhận hỗ trợ đổi mới hoặc hoàn tiền theo quy định.');

  const loadSellerData = async () => {
    try {
      const [vRes, tRes, kRes] = await Promise.all([
        ecosystemApi.getVouchers(shopId),
        ecosystemApi.listTenders(),
        ecosystemApi.getSupportTickets(),
      ]);
      setVouchers(vRes.shopVouchers);
      setTenders(tRes.tenders);
      setTickets(kRes.tickets);
      if (tRes.tenders.length > 0 && !bidTenderId) {
        setBidTenderId(tRes.tenders[0].tender_id);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadSellerData();
  }, [activeUser?.user_id, shopId]);

  if (activeUser?.role !== 'SHOP_OWNER' && activeUser?.role !== 'PLATFORM_ADMIN') {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
        Cổng Cửa hàng dành cho tài khoản <code>SHOP_OWNER</code> (<code>u-ap-owner</code>,{' '}
        <code>u-ml-owner</code>, <code>u-hg-owner</code>). Hãy chọn qua <strong>RoleSwitcher</strong>.
      </div>
    );
  }

  const handleCreateVoucher = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      const res = await ecosystemApi.createShopVoucher(shopId, {
        code,
        discountType,
        discountValue: Number(discountValue),
        minOrderValue: Number(minOrderValue),
        maxDiscountCap: discountType === 'PERCENT' ? Number(maxDiscountCap) : undefined,
        usageLimit: 100,
      });
      setMsg(res.message);
      await loadSellerData();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Tạo voucher thất bại');
    }
  };

  const handleSubmitBid = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      const res = await ecosystemApi.submitTenderBid(bidTenderId, {
        bidUnitPrice: Number(bidUnitPrice),
        totalBidAmount: Number(totalBidAmount),
        warrantyMonths: Number(warrantyMonths),
        deliveryDays: Number(deliveryDays),
        note: bidNote,
      });
      setMsg(`${res.message} (${res.bidId})`);
      await loadSellerData();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Nộp giá thầu thất bại');
    }
  };

  const handleRespondTicket = async (ticketId: string) => {
    setMsg(null);
    setErr(null);
    try {
      const res = await ecosystemApi.shopRespondTicket(shopId, ticketId, {
        shopResponse: shopRespText,
        agreeToRefund: true,
      });
      setMsg(res.message);
      await loadSellerData();
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Gửi giải trình thất bại');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <Store className="h-5 w-5 text-indigo-600" />
            Cổng Cửa Hàng ({shopId}) — Voucher, Báo Giá Thầu & Giải Trình
          </h1>
          <p className="text-xs text-slate-500">
            Phát hành mã giảm giá riêng của Shop, nộp giá thầu B2B cạnh tranh và xử lý khiếu nại
          </p>
        </div>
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
        {/* Shop Voucher Manager */}
        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <Ticket className="h-4 w-4 text-orange-600" />
            Quản Lý Voucher Của {shopId}
          </h2>
          <form onSubmit={handleCreateVoucher} className="grid grid-cols-2 gap-2 text-xs">
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="Mã voucher"
              className="rounded border border-slate-300 px-2.5 py-1.5 font-mono uppercase"
              required
            />
            <select
              value={discountType}
              onChange={(e) => setDiscountType(e.target.value as typeof discountType)}
              className="rounded border border-slate-300 px-2 py-1.5"
            >
              <option value="FIXED_AMOUNT">FIXED_AMOUNT (VNĐ)</option>
              <option value="PERCENT">PERCENT (%)</option>
            </select>
            <input
              type="number"
              value={discountValue}
              onChange={(e) => setDiscountValue(Number(e.target.value))}
              placeholder="Giá trị giảm"
              className="rounded border border-slate-300 px-2.5 py-1.5"
            />
            <input
              type="number"
              value={minOrderValue}
              onChange={(e) => setMinOrderValue(Number(e.target.value))}
              placeholder="Đơn tối thiểu"
              className="rounded border border-slate-300 px-2.5 py-1.5"
            />
            {discountType === 'PERCENT' && (
              <input
                type="number"
                value={maxDiscountCap}
                onChange={(e) => setMaxDiscountCap(Number(e.target.value))}
                placeholder="Giảm tối đa (VNĐ)"
                className="col-span-2 rounded border border-slate-300 px-2.5 py-1.5"
              />
            )}
            <button
              type="submit"
              className="col-span-2 rounded-lg bg-indigo-600 py-2 font-semibold text-white hover:bg-indigo-700"
            >
              Phát Hành Voucher Shop
            </button>
          </form>

          <div className="space-y-2 border-t border-slate-100 pt-3 text-xs">
            {vouchers.map((v) => (
              <div
                key={v.code}
                className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 p-2.5"
              >
                <div>
                  <span className="font-mono font-bold text-indigo-700">{v.code}</span>
                  <p className="text-slate-600">{v.description}</p>
                </div>
                <StatusBadge status={v.status} />
              </div>
            ))}
          </div>
        </section>

        {/* Submit B2B Tender Bid */}
        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <Gavel className="h-4 w-4 text-emerald-600" />
            Nộp Giá Chào Gói Thầu B2B
          </h2>
          <form onSubmit={handleSubmitBid} className="space-y-2 text-xs">
            <select
              value={bidTenderId}
              onChange={(e) => setBidTenderId(e.target.value)}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5"
            >
              {tenders.map((t) => (
                <option key={t.tender_id} value={t.tender_id}>
                  [{t.status}] {t.tender_id} — {t.title} (Trần: {formatVnd(t.max_budget)})
                </option>
              ))}
            </select>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-slate-500">Đơn giá chào (đ)</label>
                <input
                  type="number"
                  value={bidUnitPrice}
                  onChange={(e) => setBidUnitPrice(Number(e.target.value))}
                  className="mt-0.5 w-full rounded border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="text-slate-500">Tổng giá chào (đ)</label>
                <input
                  type="number"
                  value={totalBidAmount}
                  onChange={(e) => setTotalBidAmount(Number(e.target.value))}
                  className="mt-0.5 w-full rounded border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="text-slate-500">Bảo hành (tháng)</label>
                <input
                  type="number"
                  value={warrantyMonths}
                  onChange={(e) => setWarrantyMonths(Number(e.target.value))}
                  className="mt-0.5 w-full rounded border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="text-slate-500">Giao hàng (ngày)</label>
                <input
                  type="number"
                  value={deliveryDays}
                  onChange={(e) => setDeliveryDays(Number(e.target.value))}
                  className="mt-0.5 w-full rounded border border-slate-300 px-2.5 py-1.5"
                />
              </div>
            </div>
            <textarea
              rows={2}
              value={bidNote}
              onChange={(e) => setBidNote(e.target.value)}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5"
            />
            <button
              type="submit"
              className="w-full rounded-lg bg-emerald-600 py-2 font-semibold text-white hover:bg-emerald-700"
            >
              Gửi Hồ Sơ Chào Giá Thầu
            </button>
          </form>
        </section>
      </div>

      {/* Shop Dispute Tickets */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm text-xs">
        <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <MessageSquare className="h-4 w-4 text-rose-600" />
          Ticket Khiếu Nại Liên Quan Đến {shopId} ({tickets.length})
        </h2>
        <div className="mt-3 space-y-2">
          {tickets.map((t) => (
            <div key={t.ticket_id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3">
              <div>
                <span className="font-mono font-bold">{t.ticket_id}</span> · Đơn {t.order_id} · Yêu cầu{' '}
                <strong>{formatVnd(t.requested_refund_amount)}</strong>
                <p className="mt-0.5 text-slate-600">{t.description}</p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={t.status} />
                {t.status === 'OPEN' && (
                  <>
                    <input
                      type="text"
                      value={shopRespText}
                      onChange={(e) => setShopRespText(e.target.value)}
                      className="rounded border border-slate-300 px-2 py-1"
                    />
                    <button
                      type="button"
                      onClick={() => handleRespondTicket(t.ticket_id)}
                      className="rounded bg-slate-900 px-3 py-1 font-semibold text-white hover:bg-slate-800"
                    >
                      Gửi Giải Trình
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
