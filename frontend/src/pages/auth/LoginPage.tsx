import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Building2, Lock, Mail, ShieldCheck, Store } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { getHomeRouteForRole, useAuthStore } from '../../stores/authStore';

const DEMO_SHORTCUTS = [
  { label: 'Admin Sàn', email: 'admin@officehub.vn', roleTag: 'ADMIN' },
  { label: 'Shop An Phát', email: 'anphat@officehub.vn', roleTag: 'SHOP 1' },
  { label: 'Shop Minh Long', email: 'minhlong@officehub.vn', roleTag: 'SHOP 2' },
  { label: 'Shop Hoàng Gia', email: 'hoanggia@officehub.vn', roleTag: 'SHOP 3' },
  { label: 'Khách Sao Việt', email: 'muahang@saoviet.vn', roleTag: 'BUYER' },
  { label: 'Duyệt PR Sao Việt', email: 'duyet@saoviet.vn', roleTag: 'APPROVER' },
];

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, loading } = useAuthStore();

  const [email, setEmail] = useState('muahang@saoviet.vn');
  const [password, setPassword] = useState('123456');
  const [error, setError] = useState<string | null>(null);

  const from = (location.state as { from?: string } | null)?.from;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const user = await login(email, password);
      if (user.role === 'PLATFORM_ADMIN' || user.role === 'SHOP_OWNER') {
        navigate(getHomeRouteForRole(user.role), { replace: true });
      } else {
        navigate(from || '/', { replace: true });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Email hoặc mật khẩu không chính xác.');
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl md:grid-cols-2">
        {/* Left Brand Panel */}
        <div className="flex flex-col justify-between bg-slate-900 p-8 text-white">
          <div>
            <Link to="/" className="inline-flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-orange-600 text-base font-extrabold">
                OH
              </div>
              <span className="text-lg font-extrabold tracking-tight">OfficeHub B2B</span>
            </Link>
            <h1 className="mt-8 text-2xl font-extrabold leading-snug">
              Sàn Thương Mại Điện Tử Doanh Nghiệp Đa Cửa Hàng
            </h1>
            <p className="mt-3 text-sm text-slate-300 leading-relaxed">
              Quản lý mua sắm B2B chuyên nghiệp với giá sỉ 4 bậc, phê duyệt PR, đấu thầu ngược RFQ,
              thanh toán VietQR Vietcombank & kiến trúc AWS Serverless.
            </p>
          </div>

          <div className="mt-8 space-y-2.5 text-xs text-slate-300">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-orange-400" />
              <span>Phân quyền tách biệt: Khách hàng B2B • 3 Chủ Shop • Admin Sàn</span>
            </div>
            <div className="flex items-center gap-2">
              <Building2 className="h-4 w-4 text-orange-400" />
              <span>VietQR Vietcombank 9344566957 (TRAN THANH LUON)</span>
            </div>
            <div className="flex items-center gap-2">
              <Store className="h-4 w-4 text-orange-400" />
              <span>Chưa đăng nhập vẫn lướt xem 3 Shop tại Trang Khách</span>
            </div>
          </div>
        </div>

        {/* Right Form Panel */}
        <div className="p-8">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-slate-900">Đăng nhập hệ thống</h2>
            <Link to="/" className="text-xs font-semibold text-orange-600 hover:underline">
              ← Trang Khách
            </Link>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Hệ thống tự động chuyển bạn vào đúng Portal (Admin / Shop / Khách hàng).
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
                {error}
              </div>
            )}

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Email đăng nhập
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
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
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-orange-500 focus:outline-none"
                />
              </div>
            </div>

            <Button type="submit" variant="primary" size="lg" loading={loading} className="w-full">
              Đăng nhập
            </Button>
          </form>

          {/* Quick Demo Fill */}
          <div className="mt-6 border-t border-slate-100 pt-4">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
              Chọn nhanh tài khoản Demo (MK: 123456)
            </p>
            <div className="grid grid-cols-2 gap-2">
              {DEMO_SHORTCUTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword('123456');
                  }}
                  className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-left text-xs hover:border-orange-300 hover:bg-orange-50"
                >
                  <span className="font-medium text-slate-800">{acc.label}</span>
                  <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-bold text-orange-600 border border-slate-200">
                    {acc.roleTag}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4 text-xs">
            <Link to="/register" className="font-semibold text-orange-600 hover:underline">
              Đăng ký Khách hàng B2B
            </Link>
            <Link to="/register-shop" className="font-semibold text-slate-700 hover:text-orange-600">
              Đăng ký Mở Shop →
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};
