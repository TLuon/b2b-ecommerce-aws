import { create } from 'zustand';
import { ecosystemApi, WalletBalanceResponse } from '../services/ecosystemApi';

interface WalletState {
  wallet: WalletBalanceResponse | null;
  loading: boolean;
  error: string | null;
  fetchWallet: (companyId?: string) => Promise<void>;
  clearWallet: () => void;
}

export const useWalletStore = create<WalletState>((set) => ({
  wallet: null,
  loading: false,
  error: null,

  fetchWallet: async (companyId?: string) => {
    set({ loading: true, error: null });
    try {
      const wallet = await ecosystemApi.getWalletBalance(companyId);
      set({ wallet, loading: false });
    } catch (err) {
      set({
        loading: false,
        error: err instanceof Error ? err.message : 'Không thể tải ví sàn',
      });
    }
  },

  clearWallet: () => set({ wallet: null, error: null }),
}));
