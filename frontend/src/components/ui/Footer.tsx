import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, Layers, Truck, CreditCard } from 'lucide-react';

export const Footer: React.FC = () => {
  return (
    <footer className="mt-16 border-t border-slate-200 bg-slate-900 text-slate-300">
      <div className="mx-auto grid max-w-7xl grid-cols-1 gap-8 px-4 py-10 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <div className="flex items-center gap-2 text-lg font-extrabold text-white">
            <span className="rounded-lg bg-[#EE4D2D] px-2 py-0.5 text-sm">OH</span>
            OfficeHub B2B
          </div>
          <p className="mt-3 text-xs leading-relaxed text-slate-400">
            Sàn thương mại điện tử B2B đa gian hàng trên kiến trúc Serverless AWS (Step Functions Saga, DynamoDB, SQS DLQ).
          </p>
        </div>

        <div>
          <h4 className="mb-3 text-xs font-bold uppercase tracking-wider text-white">Mua sắm Doanh nghiệp</h4>
          <ul className="space-y-2 text-xs">
            <li><Link to="/catalog" className="hover:text-white">Danh mục sản phẩm sỉ</Link></li>
            <li><Link to="/flash-sales" className="hover:text-white">Flash Sale Giờ Vàng</Link></li>
            <li><Link to="/tenders" className="hover:text-white">Đấu thầu & Báo giá RFQ</Link></li>
            <li><Link to="/register-shop" className="text-orange-400 hover:text-orange-300">Đăng ký mở Gian hàng</Link></li>
          </ul>
        </div>

        <div>
          <h4 className="mb-3 text-xs font-bold uppercase tracking-wider text-white">Cam kết B2B</h4>
          <ul className="space-y-2 text-xs text-slate-400">
            <li className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-emerald-400" /> Xuất hóa đơn GTGT 100%</li>
            <li className="flex items-center gap-2"><Layers className="h-4 w-4 text-blue-400" /> Giá sỉ 4 bậc & MOQ linh hoạt</li>
            <li className="flex items-center gap-2"><CreditCard className="h-4 w-4 text-amber-400" /> VietQR & Công nợ Net-30</li>
            <li className="flex items-center gap-2"><Truck className="h-4 w-4 text-orange-400" /> Giao hàng tách lô đa kho</li>
          </ul>
        </div>

        <div>
          <h4 className="mb-3 text-xs font-bold uppercase tracking-wider text-white">Cổng vận hành</h4>
          <ul className="space-y-2 text-xs">
            <li><Link to="/seller/products" className="hover:text-white">Seller Center — Quản lý SKU</Link></li>
            <li><Link to="/seller/inventory" className="hover:text-white">Seller Center — Tồn kho</Link></li>
            <li><Link to="/admin/shops" className="hover:text-white">Platform Admin — Duyệt Shop</Link></li>
            <li><Link to="/admin/product-approvals" className="hover:text-white">Platform Admin — Duyệt Sản phẩm</Link></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-slate-800 py-4 text-center text-xs text-slate-500">
        © 2026 OfficeHub B2B Enterprise · AWS Serverless Saga Pattern
      </div>
    </footer>
  );
};
