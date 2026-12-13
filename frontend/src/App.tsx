import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { AdminCloudOpsPage } from './pages/admin/AdminCloudOpsPage';
import { AdminOperationsPage } from './pages/admin/AdminOperationsPage';
import { CoreMarketplacePage } from './pages/buyer/CoreMarketplacePage';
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

          {/* === PERSON A ROUTES (Storefront, Catalog, Cart, Checkout/VietQR, PR Approval, Seller Orders) === */}
          <Route path="/catalog" element={<CoreMarketplacePage initialPage="catalog" />} />
          <Route path="/storefront" element={<CoreMarketplacePage initialPage="storefront" />} />
          <Route path="/products/:sku" element={<CoreMarketplacePage initialPage="product" />} />
          <Route path="/cart" element={<CoreMarketplacePage initialPage="cart" />} />
          <Route path="/checkout" element={<CoreMarketplacePage initialPage="checkout" />} />
          <Route path="/purchase-requests" element={<CoreMarketplacePage initialPage="pr-inbox" />} />
          <Route path="/seller/orders" element={<CoreMarketplacePage initialPage="seller" />} />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppShell>
    </BrowserRouter>
  );
}
