import React, { useEffect, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuthStore } from '../../stores/authStore';
import { useCartStore } from '../../stores/cartStore';
import { useAppStore } from '../../stores/useAppStore';
import CartPage from './CartPage.jsx';
import CatalogPage from './CatalogPage.jsx';
import CheckoutPage from './CheckoutPage.jsx';
import PRInboxPage from './PRInboxPage.jsx';
import ProductDetailPage from './ProductDetailPage.jsx';
import StorefrontPage from './StorefrontPage.jsx';
import SellerPortalPage from '../seller/SellerPortalPage.jsx';

type CorePageKey =
  | 'catalog'
  | 'storefront'
  | 'product'
  | 'cart'
  | 'checkout'
  | 'pr-inbox'
  | 'seller';

const PAGE_TO_ROUTE: Partial<Record<CorePageKey, string>> = {
  catalog: '/catalog',
  storefront: '/storefront',
  cart: '/cart',
  checkout: '/checkout',
  'pr-inbox': '/purchase-requests',
  seller: '/seller/orders',
};

export const CoreMarketplacePage: React.FC<{ initialPage: CorePageKey }> = ({
  initialPage,
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const { activeUser } = useAuthStore();
  const activeUserId = activeUser?.user_id;
  const { items: sharedCartItems } = useCartStore();
  const { page, setPage, loadUsers, switchUser, users, refreshCartPricing } =
    useAppStore();

  const syncedRef = useRef(false);

  useEffect(() => {
    syncedRef.current = false;
    setPage(initialPage);
  }, [initialPage, setPage]);

  useEffect(() => {
    if (users.length === 0) {
      loadUsers();
    }
  }, [users.length, loadUsers]);

  useEffect(() => {
    if (activeUserId && users.length > 0) {
      switchUser(activeUserId);
      setPage(initialPage);
    }
  }, [activeUserId, users.length, initialPage, switchUser, setPage]);

  useEffect(() => {
    const mapped = sharedCartItems.map((s) => ({ skuCode: s.skuCode, qty: s.qty }));
    const current = useAppStore.getState().cartItems;
    const same =
      mapped.length === current.length &&
      mapped.every((m, idx) => m.skuCode === current[idx]?.skuCode && m.qty === current[idx]?.qty);
    if (!same) {
      useAppStore.setState({ cartItems: mapped });
      if (mapped.length > 0) {
        refreshCartPricing();
      } else {
        useAppStore.setState({ cartPricing: null, cartError: null });
      }
    }
  }, [sharedCartItems, refreshCartPricing]);

  useEffect(() => {
    if (page === initialPage) {
      syncedRef.current = true;
      return;
    }
    if (!syncedRef.current) {
      return;
    }
    const targetRoute = PAGE_TO_ROUTE[page as CorePageKey];
    if (
      targetRoute &&
      location.pathname !== targetRoute &&
      (page === 'cart' || page === 'checkout' || page === 'catalog' || page === 'pr-inbox')
    ) {
      navigate(targetRoute);
    }
  }, [page, initialPage, location.pathname, navigate]);

  switch (page) {
    case 'storefront':
      return <StorefrontPage />;
    case 'product':
      return <ProductDetailPage />;
    case 'cart':
      return <CartPage />;
    case 'checkout':
      return <CheckoutPage />;
    case 'pr-inbox':
      return <PRInboxPage />;
    case 'seller':
      return <SellerPortalPage />;
    case 'catalog':
    default:
      return <CatalogPage />;
  }
};
