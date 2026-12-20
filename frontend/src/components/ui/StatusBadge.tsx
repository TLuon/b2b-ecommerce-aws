import React from 'react';

const STATUS_STYLE_MAP: Record<string, { label: string; cls: string }> = {
  VERIFIED: { label: 'KYB Đã duyệt', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  PENDING_KYB: { label: 'Chờ duyệt KYB', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  PENDING_APPROVAL: { label: 'Chờ Admin duyệt', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  PENDING_REVIEW: { label: 'Chờ kiểm duyệt', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  APPROVED: { label: 'Đã duyệt', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  ACTIVE: { label: 'Đang hoạt động', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  SUSPENDED: { label: 'Đang tạm khóa', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  REJECTED: { label: 'Đã từ chối', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  AWAITING_PAYMENT: { label: 'Chờ chuyển khoản', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
  AWAITING_TRANSFER: { label: 'Chờ chuyển khoản', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
  CONFIRMED: { label: 'Đã xác nhận', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  CONFIRMED_FROM_TENDER: { label: 'Đơn từ Đấu thầu', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  PACKING: { label: 'Chờ đóng gói', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  IN_TRANSIT: { label: 'Đang giao hàng', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
  DELIVERED: { label: 'Đã giao hàng', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  CANCELLED_BY_BUYER: { label: 'Khách đã hủy', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  CANCELLED_COMPENSATED: { label: 'Đã hủy (Rollback)', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  CANCELLED: { label: 'Đã hủy', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  PAID_OUT: { label: 'Đã chi trả', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  PENDING_PAYOUT: { label: 'Chờ đối soát', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  OPEN_BIDDING: { label: 'Đang mở thầu', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
  AWARDED: { label: 'Đã trao thầu', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  RESOLVED: { label: 'Đã giải quyết', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
};

export function formatVnd(amount: number | string | null | undefined): string {
  const num = Number(amount || 0);
  return `${Math.round(num).toLocaleString('vi-VN')}đ`;
}

export const StatusBadge: React.FC<{ status?: string | null; className?: string }> = ({
  status,
  className = '',
}) => {
  const key = String(status || 'UNKNOWN').toUpperCase();
  const cfg = STATUS_STYLE_MAP[key] || {
    label: key,
    cls: 'bg-slate-100 text-slate-700 border-slate-200',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold whitespace-nowrap ${cfg.cls} ${className}`}
    >
      {cfg.label}
    </span>
  );
};
