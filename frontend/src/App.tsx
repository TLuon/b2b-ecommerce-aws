import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { AdminCloudOpsPage } from './pages/admin/AdminCloudOpsPage';
import { AdminOperationsPage } from './pages/admin/AdminOperationsPage';
import { FlashSaleHomePage } from './pages/buyer/FlashSaleHomePage';
import { PostSalePage } from './pages/buyer/PostSalePage';
import { TendersPage } from './pages/buyer/TendersPage';
import { WalletPage } from './pages/buyer/WalletPage';
import { SellerVouchersTendersPage } from './pages/seller/SellerVouchersTendersPage';

export default function App() {
  return (
    <BrowserRouter>
      <AppShell>
        <Routes>
          {/* === PERSON B ROUTES (8 Screens across Buyer, Seller, Admin) === */}
          <Route path="/" element={<FlashSaleHomePage />} />
          <Route path="/wallet" element={<WalletPage />} />
          <Route path="/tenders" element={<TendersPage />} />
          <Route path="/post-sale" element={<PostSalePage />} />
          <Route path="/seller" element={<SellerVouchersTendersPage />} />
          <Route path="/admin/operations" element={<AdminOperationsPage />} />
          <Route path="/admin/cloud-ops" element={<AdminCloudOpsPage />} />

          {/* === PERSON A ROUTES (Reserved for Storefront, Cart, VietQR, PR Approval, Seller Orders) === */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppShell>
    </BrowserRouter>
  );
}
