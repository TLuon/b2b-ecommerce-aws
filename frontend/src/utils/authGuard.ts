import { useAuthStore } from '../stores/authStore';

/**
 * Calls Person B's `useAuthStore.getState().requireAuthOrRun` if available;
 * otherwise verifies `activeUser` and runs callback when signed in.
 */
export function requireAuthOrRun(callback: () => void, onNeedLogin?: () => void): void {
  const state = useAuthStore.getState() as any;
  if (typeof state.requireAuthOrRun === 'function') {
    state.requireAuthOrRun(callback);
    return;
  }
  if (state.activeUser) {
    callback();
    return;
  }
  if (onNeedLogin) {
    onNeedLogin();
  } else {
    window.alert('Vui lòng chọn tài khoản / đăng nhập ở thanh điều hướng trên cùng để thực hiện thao tác này.');
  }
}
