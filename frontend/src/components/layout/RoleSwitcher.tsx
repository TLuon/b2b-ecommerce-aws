import React from 'react';
import { useNavigate } from 'react-router-dom';
import { UserCheck } from 'lucide-react';
import { useAuthStore } from '../../stores/authStore';
import { useWalletStore } from '../../stores/walletStore';

export const RoleSwitcher: React.FC = () => {
  const navigate = useNavigate();
  const { activeUser, demoUsers, switchUser } = useAuthStore();
  const { fetchWallet, clearWallet } = useWalletStore();

  const handleChange = async (e: React.ChangeEvent<HTMLSelectElement>) => {
    const selectedId = e.target.value;
    const user = await switchUser(selectedId);
    if (!user) return;

    if (user.role === 'SHOP_OWNER') {
      clearWallet();
      navigate('/seller');
    } else if (user.role === 'PLATFORM_ADMIN') {
      clearWallet();
      navigate('/admin/operations');
    } else {
      await fetchWallet();
      navigate('/');
    }
  };

  return (
    <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5">
      <UserCheck className="h-4 w-4 text-orange-600 shrink-0" />
      <select
        aria-label="Chuyển vai trò Demo"
        value={activeUser?.user_id || 'u-sv-req'}
        onChange={handleChange}
        className="bg-transparent text-xs font-medium text-slate-800 focus:outline-none max-w-[240px]"
      >
        {demoUsers.map((u) => (
          <option key={u.user_id} value={u.user_id}>
            [{u.role}] {u.display_name}
          </option>
        ))}
      </select>
    </div>
  );
};
