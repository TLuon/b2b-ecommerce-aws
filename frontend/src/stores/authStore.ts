import { create } from 'zustand';
import {
  AuthUserProfile,
  DemoUser,
  RegisterBuyerInput,
  ecosystemApi,
} from '../services/ecosystemApi';
import {
  clearAuthToken,
  getAuthToken,
  setActiveDemoUserHeader,
  setAuthToken,
} from '../services/httpClient';

function toDemoUserShape(u: AuthUserProfile): DemoUser {
  return {
    user_id: u.userId,
    company_id: u.companyId,
    role: u.role as DemoUser['role'],
    shop_id: u.shopId,
    kyb_status: u.kybStatus,
    auto_approve_limit: u.autoApproveLimit,
    display_name: u.fullName,
    company_name: u.companyName,
  };
}

interface AuthState {
  accessToken: string | null;
  authUser: AuthUserProfile | null;
  isAuthenticated: boolean;
  hydrated: boolean;
  activeUser: DemoUser | null;
  demoUsers: DemoUser[];
  loading: boolean;
  loginModalOpen: boolean;
  pendingAction: (() => void) | null;

  hydrateSession: () => Promise<void>;
  login: (email: string, password: string) => Promise<AuthUserProfile>;
  registerBuyer: (payload: RegisterBuyerInput) => Promise<AuthUserProfile>;
  logout: () => void;
  openLoginModal: (pendingAction?: () => void) => void;
  closeLoginModal: () => void;
  requireAuthOrRun: (action: () => void) => boolean;

  // Backwards-compatible helpers for existing components
  loadDemoUsers: () => Promise<void>;
  switchUser: (userId: string) => Promise<DemoUser | null>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  accessToken: getAuthToken(),
  authUser: null,
  isAuthenticated: false,
  hydrated: false,
  activeUser: null,
  demoUsers: [],
  loading: false,
  loginModalOpen: false,
  pendingAction: null,

  hydrateSession: async () => {
    const token = getAuthToken();
    if (!token) {
      set({
        accessToken: null,
        authUser: null,
        activeUser: null,
        isAuthenticated: false,
        hydrated: true,
      });
      return;
    }
    set({ loading: true });
    try {
      const { user } = await ecosystemApi.authMe();
      setActiveDemoUserHeader(user.userId);
      set({
        accessToken: token,
        authUser: user,
        activeUser: toDemoUserShape(user),
        isAuthenticated: true,
        hydrated: true,
        loading: false,
      });
    } catch {
      clearAuthToken();
      set({
        accessToken: null,
        authUser: null,
        activeUser: null,
        isAuthenticated: false,
        hydrated: true,
        loading: false,
      });
    }
  },

  login: async (email: string, password: string) => {
    set({ loading: true });
    try {
      const res = await ecosystemApi.authLogin(email, password);
      setAuthToken(res.accessToken);
      setActiveDemoUserHeader(res.user.userId);
      const pending = get().pendingAction;
      set({
        accessToken: res.accessToken,
        authUser: res.user,
        activeUser: toDemoUserShape(res.user),
        isAuthenticated: true,
        hydrated: true,
        loading: false,
        loginModalOpen: false,
        pendingAction: null,
      });
      if (pending) {
        try {
          pending();
        } catch {
          // Ignore pending callback errors
        }
      }
      return res.user;
    } catch (err) {
      set({ loading: false });
      throw err;
    }
  },

  registerBuyer: async (payload: RegisterBuyerInput) => {
    set({ loading: true });
    try {
      const res = await ecosystemApi.authRegisterBuyer(payload);
      setAuthToken(res.accessToken);
      setActiveDemoUserHeader(res.user.userId);
      const pending = get().pendingAction;
      set({
        accessToken: res.accessToken,
        authUser: res.user,
        activeUser: toDemoUserShape(res.user),
        isAuthenticated: true,
        hydrated: true,
        loading: false,
        loginModalOpen: false,
        pendingAction: null,
      });
      if (pending) {
        try {
          pending();
        } catch {
          // Ignore pending callback errors
        }
      }
      return res.user;
    } catch (err) {
      set({ loading: false });
      throw err;
    }
  },

  logout: () => {
    clearAuthToken();
    set({
      accessToken: null,
      authUser: null,
      activeUser: null,
      isAuthenticated: false,
      pendingAction: null,
      loginModalOpen: false,
    });
  },

  openLoginModal: (pendingAction?: () => void) => {
    set({
      loginModalOpen: true,
      pendingAction: pendingAction ?? null,
    });
  },

  closeLoginModal: () => {
    set({ loginModalOpen: false, pendingAction: null });
  },

  requireAuthOrRun: (action: () => void) => {
    if (get().isAuthenticated) {
      action();
      return true;
    }
    set({ loginModalOpen: true, pendingAction: action });
    return false;
  },

  loadDemoUsers: async () => {
    try {
      const data = await ecosystemApi.getDemoUsers();
      set({ demoUsers: data.users });
    } catch {
      // Ignore if backend not ready
    }
  },

  switchUser: async (userId: string) => {
    setActiveDemoUserHeader(userId);
    const localMatch = get().demoUsers.find((u) => u.user_id === userId) || null;
    if (localMatch) {
      set({ activeUser: localMatch });
    }
    return localMatch;
  },
}));

export function getHomeRouteForRole(role?: string | null): string {
  if (role === 'PLATFORM_ADMIN') return '/admin/dashboard';
  if (role === 'SHOP_OWNER') return '/seller/dashboard';
  return '/';
}
