import React, { useEffect } from 'react';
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

export const CoreMarketplacePage: React.FC<{ initialPage: CorePageKey }> = ({
  initialPage,
}) => {
  const { activeUser } = useAuthStore();
  const activeUserId = activeUser?.user_id;
  const { items: sharedCartItems } = useCartStore();
  const { page, setPage, loadUsers, switchUser, users, cartItems, refreshCartPricing } =
    useAppStore();

  useEffect(() => {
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
    if (sharedCartItems.length === 0) return;
    const merged = [...cartItems];
    let changed = false;
    for (const sItem of sharedCartItems) {
      const idx = merged.findIndex((m) => m.skuCode === sItem.skuCode);
      if (idx === -1) {
        merged.push({ skuCode: sItem.skuCode, qty: sItem.qty });
        changed = true;
      }
    }
    if (changed) {
      useAppStore.setState({ cartItems: merged });
      refreshCartPricing();
    }
  }, [sharedCartItems, cartItems, refreshCartPricing]);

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
