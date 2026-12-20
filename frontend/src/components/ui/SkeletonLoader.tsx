import React from 'react';

interface SkeletonLoaderProps {
  count?: number;
  variant?: 'product' | 'shop' | 'row';
}

export const SkeletonLoader: React.FC<SkeletonLoaderProps> = ({ count = 4, variant = 'product' }) => {
  if (variant === 'row') {
    return (
      <div className="space-y-3">
        {Array.from({ length: count }).map((_, idx) => (
          <div key={idx} className="h-14 animate-pulse rounded-xl bg-slate-200/80" />
        ))}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="overflow-hidden rounded-xl border border-slate-200 bg-white p-3">
          <div className={`${variant === 'shop' ? 'h-28' : 'aspect-square'} animate-pulse rounded-lg bg-slate-200`} />
          <div className="mt-3 h-4 w-3/4 animate-pulse rounded bg-slate-200" />
          <div className="mt-2 h-4 w-1/2 animate-pulse rounded bg-slate-200" />
        </div>
      ))}
    </div>
  );
};
