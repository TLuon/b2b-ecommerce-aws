import React from 'react';

export function formatVnd(amount: number): string {
  return `${Math.round(amount).toLocaleString('vi-VN')} đ`;
}

export function formatEpoch(epochSec: number): string {
  if (!epochSec) return '—';
  return new Date(epochSec * 1000).toLocaleString('vi-VN');
}

const BADGE_STYLES: Record<string, string> = {
  ACTIVE: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  VERIFIED: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  SUCCEEDED: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  RESOLVED: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  PAID_OUT: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  AWARDED: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  OPEN_BIDDING: 'bg-blue-100 text-blue-800 border-blue-200',
  SUBMITTED: 'bg-blue-100 text-blue-800 border-blue-200',
  READY: 'bg-indigo-100 text-indigo-800 border-indigo-200',
  GOLD: 'bg-amber-100 text-amber-800 border-amber-200',
  PLATINUM: 'bg-purple-100 text-purple-800 border-purple-200',
  SILVER: 'bg-slate-200 text-slate-800 border-slate-300',
  PENDING_KYB: 'bg-amber-100 text-amber-800 border-amber-200',
  OPEN: 'bg-amber-100 text-amber-800 border-amber-200',
  SHOP_RESPONDED: 'bg-sky-100 text-sky-800 border-sky-200',
  SUSPENDED: 'bg-rose-100 text-rose-800 border-rose-200',
  SOLD_OUT: 'bg-rose-100 text-rose-800 border-rose-200',
  REJECTED: 'bg-rose-100 text-rose-800 border-rose-200',
  NOT_SELECTED: 'bg-slate-100 text-slate-600 border-slate-200',
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const key = (status || '').toUpperCase();
  const cls = BADGE_STYLES[key] || 'bg-slate-100 text-slate-700 border-slate-200';
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cls}`}>
      {status}
    </span>
  );
};
