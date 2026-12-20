import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Lock, Mail, ShieldCheck, X } from 'lucide-react';
import { getHomeRouteForRole, useAuthStore } from '../../stores/authStore';
import { Button } from './Button';

const QUICK_ACCOUNTS = [
  { label: 'Khách Sao Việt', email: 'muahang@saoviet.vn' },
  { label: 'Duyệt PR Sao Việt', email: 'duyet@saoviet.vn' },
  { label: 'Shop An Phát', email: 'anphat@officehub.vn' },
  { label: 'Shop Minh Long', email: 'minhlong@officehub.vn' },
  { label: 'Admin Sàn', email: 'admin@officehub.vn' },
];

export const LoginModal: React.FC = () => {
  const navigate = useNavigate();
  const { loginModalOpen, closeLoginModal, login, loading } = useAuthStore();
  const [email, setEmail] = useState('muahang@saoviet.vn');
  const [password, setPassword] = useState('123456');
  const [error, setError] = useState<string | null>(null);

  if (!loginModalOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const user = await login(email, password);
      if (user.role === 'PLATFORM_ADMIN' || user.role === 'SHOP_OWNER') {
        navigate(getHomeRouteForRole(user.role));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Đăng nhập thất bại.');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-xs">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl border border-slate-200">
        <div className="flex items-start justify-between">
          <div>
            <span className="inline-flex items-center gap-1 rounded-full bg-orange-50 px-2.5 py-0.5 text-[11px] font-semibold text-orange-700 border border-orange-200">
              <ShieldCheck className="h-3.5 w-3.5" /> OfficeHub B2B Enterprise
            </span>
            <h3 className="mt-2 text-lg font-bold text-slate-900">
              Đăng nhập để tiếp tục mua sắm
            </h3>
            <p className="text-xs text-slate-500">
              Đăng nhập để thêm vào giỏ hàng, thanh toán VietQR hoặc chat trực tiếp với Shop.
            </p>
          </div>
          <button
            type="button"
            onClick={closeLoginModal}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Email</label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="email@company.vn"
                className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-orange-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Mật khẩu</label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••"
                className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-orange-500 focus:outline-none"
              />
            </div>
          </div>

          <Button type="submit" variant="primary" size="lg" loading={loading} className="w-full">
            Đăng nhập ngay
          </Button>
        </form>

        <div className="mt-4 border-t border-slate-100 pt-3">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            Điền nhanh tài khoản Demo (MK: 123456)
          </p>
          <div className="flex flex-wrap gap-1.5">
            {QUICK_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setEmail(acc.email);
                  setPassword('123456');
                }}
                className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-medium text-slate-700 hover:border-orange-300 hover:bg-orange-50 hover:text-orange-700"
              >
                {acc.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 flex items-center justify-between text-xs text-slate-500">
          <Link
            to="/register"
            onClick={closeLoginModal}
            className="font-semibold text-orange-600 hover:underline"
          >
            Đăng ký Khách hàng B2B
          </Link>
          <Link
            to="/register-shop"
            onClick={closeLoginModal}
            className="font-semibold text-slate-700 hover:text-orange-600 hover:underline"
          >
            Đăng ký Mở Shop →
          </Link>
        </div>
      </div>
    </div>
  );
};
