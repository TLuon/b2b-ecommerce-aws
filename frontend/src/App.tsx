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
import { HomePage } from './pages/HomePage';
import { CatalogPage } from './pages/CatalogPage';
import { ShopStorefrontPage } from './pages/ShopStorefrontPage';
import { ProductDetailPage } from './pages/ProductDetailPage';
import { RegisterShopPage } from './pages/RegisterShopPage';
import { SellerProductsPage } from './pages/SellerProductsPage';
import { SellerInventoryPage } from './pages/SellerInventoryPage';
import { SellerProfilePage } from './pages/SellerProfilePage';
import { AdminShopsPage } from './pages/AdminShopsPage';
import { AdminProductApprovalsPage } from './pages/AdminProductApprovalsPage';

export default function App() {
  return (
    <BrowserRouter>
      <AppShell>
        <Routes>
          {/* === WEEK 3 PERSON A PUBLIC & STOREFRONT ROUTES === */}
          <Route path="/" element={<HomePage />} />
          <Route path="/catalog" element={<CatalogPage />} />
          <Route path="/shops/:shopId" element={<ShopStorefrontPage />} />
          <Route path="/products/:sku" element={<ProductDetailPage />} />
          <Route path="/register-shop" element={<RegisterShopPage />} />

          {/* === WEEK 3 PERSON A SELLER & ADMIN APPROVAL ROUTES === */}
          <Route path="/seller/products" element={<SellerProductsPage />} />
          <Route path="/seller/inventory" element={<SellerInventoryPage />} />
          <Route path="/seller/profile" element={<SellerProfilePage />} />
          <Route path="/admin/shops" element={<AdminShopsPage />} />
          <Route path="/admin/product-approvals" element={<AdminProductApprovalsPage />} />

          {/* === PERSON B ROUTES === */}
          <Route path="/flash-sales" element={<FlashSaleHomePage />} />
          <Route path="/wallet" element={<WalletPage />} />
          <Route path="/tenders" element={<TendersPage />} />
          <Route path="/post-sale" element={<PostSalePage />} />
          <Route path="/seller" element={<SellerVouchersTendersPage />} />
          <Route path="/admin/operations" element={<AdminOperationsPage />} />
          <Route path="/admin/cloud-ops" element={<AdminCloudOpsPage />} />

          {/* === PERSON A CORE TRANSACTIONAL ROUTES === */}
          <Route path="/marketplace" element={<CoreMarketplacePage initialPage="catalog" />} />
          <Route path="/storefront" element={<CoreMarketplacePage initialPage="storefront" />} />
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
