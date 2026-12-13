import { create } from 'zustand';
import { DemoUser, ecosystemApi } from '../services/ecosystemApi';
import { setActiveDemoUserHeader } from '../services/httpClient';

interface AuthState {
  activeUser: DemoUser | null;
  demoUsers: DemoUser[];
  loading: boolean;
  loadDemoUsers: () => Promise<void>;
  switchUser: (userId: string) => Promise<DemoUser | null>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  activeUser: null,
  demoUsers: [],
  loading: false,

  loadDemoUsers: async () => {
    set({ loading: true });
    try {
      const data = await ecosystemApi.getDemoUsers();
      setActiveDemoUserHeader(data.activeUser.user_id);
      set({
        activeUser: data.activeUser,
        demoUsers: data.users,
        loading: false,
      });
    } catch {
      set({ loading: false });
    }
  },

  switchUser: async (userId: string) => {
    setActiveDemoUserHeader(userId);
    const localMatch = get().demoUsers.find((u) => u.user_id === userId) || null;
    if (localMatch) {
      set({ activeUser: localMatch });
    }
    try {
      const data = await ecosystemApi.getDemoUsers();
      set({ activeUser: data.activeUser, demoUsers: data.users });
      return data.activeUser;
    } catch {
      return localMatch;
    }
  },
}));
