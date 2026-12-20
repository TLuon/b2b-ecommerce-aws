import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { getHomeRouteForRole, useAuthStore } from '../../stores/authStore';

export type PortalGroup = 'BUYER' | 'SHOP_OWNER' | 'PLATFORM_ADMIN';

const BUYER_ROLES = new Set(['REQUESTER', 'APPROVER', 'ACCOUNTANT', 'COMP_ADMIN']);

function roleMatchesPortal(role: string, allowed: PortalGroup[]): boolean {
  if (allowed.includes('PLATFORM_ADMIN') && role === 'PLATFORM_ADMIN') return true;
  if (allowed.includes('SHOP_OWNER') && role === 'SHOP_OWNER') return true;
  if (allowed.includes('BUYER') && BUYER_ROLES.has(role)) return true;
  return false;
}

export const ProtectedRoute: React.FC<{
  allowed: PortalGroup[];
  children: React.ReactNode;
}> = ({ allowed, children }) => {
  const location = useLocation();
  const { isAuthenticated, hydrated, authUser } = useAuthStore();

  if (!hydrated) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-slate-500">
        Đang tải phiên đăng nhập...
      </div>
    );
  }

  if (!isAuthenticated || !authUser) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (!roleMatchesPortal(authUser.role, allowed)) {
    return <Navigate to={getHomeRouteForRole(authUser.role)} replace />;
  }

  return <>{children}</>;
};
