import React, { useEffect } from 'react'
import Navbar from './components/layout/Navbar'
import CartPage from './pages/buyer/CartPage'
import CatalogPage from './pages/buyer/CatalogPage'
import CheckoutPage from './pages/buyer/CheckoutPage'
import PRInboxPage from './pages/buyer/PRInboxPage'
import ProductDetailPage from './pages/buyer/ProductDetailPage'
import StorefrontPage from './pages/buyer/StorefrontPage'
import SellerPortalPage from './pages/seller/SellerPortalPage'
import { useAppStore } from './stores/useAppStore'

export default function App() {
  const { page, loadUsers } = useAppStore()

  useEffect(() => {
    loadUsers()
  }, [])

  const renderPage = () => {
    switch (page) {
      case 'storefront':
        return <StorefrontPage />
      case 'product':
        return <ProductDetailPage />
      case 'cart':
        return <CartPage />
      case 'checkout':
        return <CheckoutPage />
      case 'pr-inbox':
        return <PRInboxPage />
      case 'seller':
        return <SellerPortalPage />
      case 'catalog':
      default:
        return <CatalogPage />
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="mx-auto max-w-7xl px-4 py-6">{renderPage()}</main>
    </div>
  )
}
