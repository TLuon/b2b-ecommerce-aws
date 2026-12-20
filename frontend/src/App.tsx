import { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AdminSidebarLayout } from './components/layout/AdminSidebarLayout';
import { ProtectedRoute } from './components/layout/ProtectedRoute';
import { PublicBuyerLayout } from './components/layout/PublicBuyerLayout';
import { SellerSidebarLayout } from './components/layout/SellerSidebarLayout';
import { AdminCloudOpsPage } from './pages/admin/AdminCloudOpsPage';
import { AdminDashboardPage } from './pages/admin/AdminDashboardPage';
import { AdminOperationsPage } from './pages/admin/AdminOperationsPage';
import { AdminOrdersPage } from './pages/admin/AdminOrdersPage';
import { LoginPage } from './pages/auth/LoginPage';
import { RegisterBuyerPage } from './pages/auth/RegisterBuyerPage';
import { CoreMarketplacePage } from './pages/buyer/CoreMarketplacePage';
import { FlashSaleHomePage } from './pages/buyer/FlashSaleHomePage';
import { OrdersPage } from './pages/buyer/OrdersPage';
import { PostSalePage } from './pages/buyer/PostSalePage';
import { ProfilePage } from './pages/buyer/ProfilePage';
import { TendersPage } from './pages/buyer/TendersPage';
import { WalletPage } from './pages/buyer/WalletPage';
import { SellerDashboardPage } from './pages/seller/SellerDashboardPage';
import { SellerVouchersTendersPage } from './pages/seller/SellerVouchersTendersPage';
import { AdminProductApprovalsPage } from './pages/AdminProductApprovalsPage';
import { AdminShopsPage } from './pages/AdminShopsPage';
import { CatalogPage } from './pages/CatalogPage';
import { HomePage } from './pages/HomePage';
import { ProductDetailPage } from './pages/ProductDetailPage';
import { RegisterShopPage } from './pages/RegisterShopPage';
import { SellerInventoryPage } from './pages/SellerInventoryPage';
import { SellerProductsPage } from './pages/SellerProductsPage';
import { SellerProfilePage } from './pages/SellerProfilePage';
import { ShopStorefrontPage } from './pages/ShopStorefrontPage';
import { useAuthStore } from './stores/authStore';

export default function App() {
  const hydrateSession = useAuthStore((s) => s.hydrateSession);

  useEffect(() => {
    hydrateSession();
  }, [hydrateSession]);

  return (
    <BrowserRouter>
      <Routes>
        {/* === AUTH ROUTES (Full-screen, no portal shell) === */}
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterBuyerPage />} />
        <Route
          path="/register-shop"
          element={
            <PublicBuyerLayout>
              <RegisterShopPage />
            </PublicBuyerLayout>
          }
        />

        {/* === PUBLIC / GUEST & BUYER PORTAL (Header 2 tầng chuẩn Shopee x Lazada) === */}
        <Route
          path="/"
          element={
            <PublicBuyerLayout>
              <HomePage />
            </PublicBuyerLayout>
          }
        />
        <Route
          path="/flash-sales"
          element={
            <PublicBuyerLayout>
              <FlashSaleHomePage />
            </PublicBuyerLayout>
          }
        />
        <Route
          path="/catalog"
          element={
            <PublicBuyerLayout>
              <CatalogPage />
            </PublicBuyerLayout>
          }
        />
        <Route
          path="/marketplace"
          element={
            <PublicBuyerLayout>
              <CoreMarketplacePage initialPage="catalog" />
            </PublicBuyerLayout>
          }
        />
        <Route
          path="/storefront"
          element={
            <PublicBuyerLayout>
              <CoreMarketplacePage initialPage="storefront" />
            </PublicBuyerLayout>
          }
        />
        <Route
          path="/shops/:shopId"
          element={
            <PublicBuyerLayout>
              <ShopStorefrontPage />
            </PublicBuyerLayout>
          }
        />
        <Route
          path="/products/:sku"
          element={
            <PublicBuyerLayout>
              <ProductDetailPage />
            </PublicBuyerLayout>
          }
        />

        {/* Protected Buyer Routes */}
        <Route
          path="/cart"
          element={
            <ProtectedRoute allowed={['BUYER']}>
              <PublicBuyerLayout>
                <CoreMarketplacePage initialPage="cart" />
              </PublicBuyerLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/checkout"
          element={
            <ProtectedRoute allowed={['BUYER']}>
              <PublicBuyerLayout>
                <CoreMarketplacePage initialPage="checkout" />
              </PublicBuyerLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/orders"
          element={
            <ProtectedRoute allowed={['BUYER']}>
              <PublicBuyerLayout>
                <OrdersPage />
              </PublicBuyerLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/purchase-requests"
          element={
            <ProtectedRoute allowed={['BUYER']}>
              <PublicBuyerLayout>
                <CoreMarketplacePage initialPage="pr-inbox" />
              </PublicBuyerLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/wallet"
          element={
            <ProtectedRoute allowed={['BUYER']}>
              <PublicBuyerLayout>
                <WalletPage />
              </PublicBuyerLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/tenders"
          element={
            <ProtectedRoute allowed={['BUYER']}>
              <PublicBuyerLayout>
                <TendersPage />
              </PublicBuyerLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/post-sale"
          element={
            <ProtectedRoute allowed={['BUYER']}>
              <PublicBuyerLayout>
                <PostSalePage />
              </PublicBuyerLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/profile"
          element={
            <ProtectedRoute allowed={['BUYER']}>
              <PublicBuyerLayout>
                <ProfilePage />
              </PublicBuyerLayout>
            </ProtectedRoute>
          }
        />

        {/* === SELLER PORTAL (3 Shops — Isolated by SHOP_OWNER) === */}
        <Route
          path="/seller"
          element={<Navigate to="/seller/dashboard" replace />}
        />
        <Route
          path="/seller/dashboard"
          element={
            <ProtectedRoute allowed={['SHOP_OWNER']}>
              <SellerSidebarLayout>
                <SellerDashboardPage />
              </SellerSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/seller/orders"
          element={
            <ProtectedRoute allowed={['SHOP_OWNER']}>
              <SellerSidebarLayout>
                <CoreMarketplacePage initialPage="seller" />
              </SellerSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/seller/vouchers"
          element={
            <ProtectedRoute allowed={['SHOP_OWNER']}>
              <SellerSidebarLayout>
                <SellerVouchersTendersPage />
              </SellerSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/seller/tenders"
          element={
            <ProtectedRoute allowed={['SHOP_OWNER']}>
              <SellerSidebarLayout>
                <SellerVouchersTendersPage />
              </SellerSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/seller/chat"
          element={
            <ProtectedRoute allowed={['SHOP_OWNER']}>
              <SellerSidebarLayout>
                <SellerVouchersTendersPage />
              </SellerSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/seller/settlements"
          element={
            <ProtectedRoute allowed={['SHOP_OWNER']}>
              <SellerSidebarLayout>
                <CoreMarketplacePage initialPage="seller" />
              </SellerSidebarLayout>
            </ProtectedRoute>
          }
        />
        {/* Person A Seller Pages */}
        <Route
          path="/seller/products"
          element={
            <ProtectedRoute allowed={['SHOP_OWNER']}>
              <SellerSidebarLayout>
                <SellerProductsPage />
              </SellerSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/seller/inventory"
          element={
            <ProtectedRoute allowed={['SHOP_OWNER']}>
              <SellerSidebarLayout>
                <SellerInventoryPage />
              </SellerSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/seller/profile"
          element={
            <ProtectedRoute allowed={['SHOP_OWNER']}>
              <SellerSidebarLayout>
                <SellerProfilePage />
              </SellerSidebarLayout>
            </ProtectedRoute>
          }
        />

        {/* === ADMIN PORTAL (Platform Admin — Enterprise Navy Sidebar) === */}
        <Route path="/admin" element={<Navigate to="/admin/dashboard" replace />} />
        <Route
          path="/admin/dashboard"
          element={
            <ProtectedRoute allowed={['PLATFORM_ADMIN']}>
              <AdminSidebarLayout>
                <AdminDashboardPage />
              </AdminSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/operations"
          element={
            <ProtectedRoute allowed={['PLATFORM_ADMIN']}>
              <AdminSidebarLayout>
                <AdminOperationsPage />
              </AdminSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/kyb"
          element={
            <ProtectedRoute allowed={['PLATFORM_ADMIN']}>
              <AdminSidebarLayout>
                <AdminOperationsPage />
              </AdminSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/orders"
          element={
            <ProtectedRoute allowed={['PLATFORM_ADMIN']}>
              <AdminSidebarLayout>
                <AdminOrdersPage />
              </AdminSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/disputes"
          element={
            <ProtectedRoute allowed={['PLATFORM_ADMIN']}>
              <AdminSidebarLayout>
                <AdminOperationsPage />
              </AdminSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/settlements"
          element={
            <ProtectedRoute allowed={['PLATFORM_ADMIN']}>
              <AdminSidebarLayout>
                <AdminOperationsPage />
              </AdminSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/cloud-ops"
          element={
            <ProtectedRoute allowed={['PLATFORM_ADMIN']}>
              <AdminSidebarLayout>
                <AdminCloudOpsPage />
              </AdminSidebarLayout>
            </ProtectedRoute>
          }
        />
        {/* Person A Admin Pages (/admin/shops, /admin/product-approvals) */}
        <Route
          path="/admin/shops"
          element={
            <ProtectedRoute allowed={['PLATFORM_ADMIN']}>
              <AdminSidebarLayout>
                <AdminShopsPage />
              </AdminSidebarLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/product-approvals"
          element={
            <ProtectedRoute allowed={['PLATFORM_ADMIN']}>
              <AdminSidebarLayout>
                <AdminProductApprovalsPage />
              </AdminSidebarLayout>
            </ProtectedRoute>
          }
        />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
