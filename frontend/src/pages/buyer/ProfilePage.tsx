import React, { useCallback, useEffect, useState } from 'react';
import { FileText, KeyRound, MapPin, Plus, Trash2 } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { CompanyAddress, ecosystemApi } from '../../services/ecosystemApi';

export const ProfilePage: React.FC = () => {
  const [tab, setTab] = useState<'addresses' | 'vat' | 'password'>('addresses');
  const [banner, setBanner] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Addresses state
  const [addresses, setAddresses] = useState<CompanyAddress[]>([]);
  const [addrForm, setAddrForm] = useState({
    label: '',
    recipientName: '',
    phone: '',
    addressLine: '',
    isDefault: false,
  });

  // VAT Invoice info state
  const [vatForm, setVatForm] = useState({
    companyName: '',
    taxCode: '',
    taxAddress: '',
    invoiceEmail: '',
  });

  // Password state
  const [pwForm, setPwForm] = useState({
    currentPassword: '',
    newPassword: '',
    confirmPassword: '',
  });

  const loadData = useCallback(async () => {
    try {
      const [aRes, vRes] = await Promise.all([
        ecosystemApi.listAddresses(),
        ecosystemApi.getInvoiceInfo(),
      ]);
      setAddresses(aRes.addresses);
      setVatForm({
        companyName: vRes.invoiceInfo.company_name || '',
        taxCode: vRes.invoiceInfo.tax_code || '',
        taxAddress: vRes.invoiceInfo.tax_address || '',
        invoiceEmail: vRes.invoiceInfo.invoice_email || '',
      });
    } catch {
      // Ignore initial load error
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAddAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    try {
      await ecosystemApi.createAddress(addrForm);
      setAddrForm({ label: '', recipientName: '', phone: '', addressLine: '', isDefault: false });
      setBanner({ type: 'ok', text: 'Đã thêm địa chỉ nhận hàng mới.' });
      loadData();
    } catch (err) {
      setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Lỗi thêm địa chỉ.' });
    }
  };

  const handleSetDefault = async (addr: CompanyAddress) => {
    try {
      await ecosystemApi.updateAddress(addr.address_id, {
        label: addr.label,
        recipientName: addr.recipient_name,
        phone: addr.phone,
        addressLine: addr.address_line,
        isDefault: true,
      });
      setBanner({ type: 'ok', text: `Đã đặt "${addr.label}" làm địa chỉ mặc định.` });
      loadData();
    } catch (err) {
      setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Lỗi cập nhật địa chỉ.' });
    }
  };

  const handleDeleteAddress = async (addressId: string) => {
    try {
      await ecosystemApi.deleteAddress(addressId);
      setBanner({ type: 'ok', text: 'Đã xóa địa chỉ.' });
      loadData();
    } catch (err) {
      setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Lỗi xóa địa chỉ.' });
    }
  };

  const handleSaveVat = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    try {
      await ecosystemApi.updateInvoiceInfo(vatForm);
      setBanner({
        type: 'ok',
        text: 'Đã cập nhật thông tin xuất Hóa đơn VAT (tự động áp dụng cho hóa đơn mới).',
      });
    } catch (err) {
      setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Lỗi cập nhật thông tin VAT.' });
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    if (pwForm.newPassword !== pwForm.confirmPassword) {
      setBanner({ type: 'err', text: 'Mật khẩu mới xác nhận không khớp.' });
      return;
    }
    try {
      await ecosystemApi.authChangePassword(pwForm.currentPassword, pwForm.newPassword);
      setPwForm({ currentPassword: '', newPassword: '', confirmPassword: '' });
      setBanner({ type: 'ok', text: 'Đổi mật khẩu thành công.' });
    } catch (err) {
      setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Đổi mật khẩu thất bại.' });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-extrabold text-slate-900">Hồ sơ Doanh nghiệp & Sổ Địa chỉ</h1>
        <p className="text-xs text-slate-500">
          Quản lý kho/chi nhánh nhận hàng, thông tin xuất Hóa đơn VAT và bảo mật tài khoản.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setTab('addresses')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold ${
            tab === 'addresses'
              ? 'bg-orange-600 text-white'
              : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
          }`}
        >
          <MapPin className="h-3.5 w-3.5" /> Sổ Địa chỉ ({addresses.length})
        </button>
        <button
          type="button"
          onClick={() => setTab('vat')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold ${
            tab === 'vat'
              ? 'bg-orange-600 text-white'
              : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
          }`}
        >
          <FileText className="h-3.5 w-3.5" /> Thông tin Hóa đơn VAT
        </button>
        <button
          type="button"
          onClick={() => setTab('password')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold ${
            tab === 'password'
              ? 'bg-orange-600 text-white'
              : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
          }`}
        >
          <KeyRound className="h-3.5 w-3.5" /> Đổi mật khẩu
        </button>
      </div>

      {banner && (
        <div
          className={`rounded-xl border px-4 py-3 text-xs font-medium ${
            banner.type === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          {banner.text}
        </div>
      )}

      {tab === 'addresses' && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-3 lg:col-span-7">
            {addresses.map((a) => (
              <div
                key={a.address_id}
                className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
              >
                <div className="text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-900">{a.label}</span>
                    {a.is_default && (
                      <span className="rounded-full bg-orange-50 px-2 py-0.5 text-[10px] font-bold text-orange-700 border border-orange-200">
                        Mặc định
                      </span>
                    )}
                  </div>
                  <div className="mt-1 text-slate-700">
                    {a.recipient_name} · {a.phone || 'Chưa có SĐT'}
                  </div>
                  <div className="mt-0.5 text-slate-500">{a.address_line}</div>
                </div>
                <div className="flex items-center gap-1.5">
                  {!a.is_default && (
                    <Button size="sm" variant="ghost" onClick={() => handleSetDefault(a)}>
                      Đặt mặc định
                    </Button>
                  )}
                  <button
                    type="button"
                    onClick={() => handleDeleteAddress(a.address_id)}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>

          <form
            onSubmit={handleAddAddress}
            className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5"
          >
            <h3 className="text-sm font-bold text-slate-900">+ Thêm Địa chỉ nhận hàng</h3>
            <input
              required
              placeholder="Tên gợi nhớ (VD: Kho Quận 7)"
              value={addrForm.label}
              onChange={(e) => setAddrForm({ ...addrForm, label: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
            <input
              required
              placeholder="Người nhận hàng"
              value={addrForm.recipientName}
              onChange={(e) => setAddrForm({ ...addrForm, recipientName: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
            <input
              placeholder="Số điện thoại"
              value={addrForm.phone}
              onChange={(e) => setAddrForm({ ...addrForm, phone: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
            <input
              required
              placeholder="Địa chỉ chi tiết"
              value={addrForm.addressLine}
              onChange={(e) => setAddrForm({ ...addrForm, addressLine: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={addrForm.isDefault}
                onChange={(e) => setAddrForm({ ...addrForm, isDefault: e.target.checked })}
              />
              Đặt làm địa chỉ giao hàng mặc định
            </label>
            <Button type="submit" variant="primary" leftIcon={<Plus className="h-3.5 w-3.5" />} className="w-full">
              Lưu địa chỉ mới
            </Button>
          </form>
        </div>
      )}

      {tab === 'vat' && (
        <form
          onSubmit={handleSaveVat}
          className="max-w-xl space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs"
        >
          <h3 className="text-sm font-bold text-slate-900">Thông tin xuất Hóa đơn Đỏ (VAT)</h3>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Tên Công ty trên Hóa đơn</label>
            <input
              required
              value={vatForm.companyName}
              onChange={(e) => setVatForm({ ...vatForm, companyName: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Mã số thuế (MST)</label>
            <input
              required
              value={vatForm.taxCode}
              onChange={(e) => setVatForm({ ...vatForm, taxCode: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Địa chỉ đăng ký thuế</label>
            <input
              value={vatForm.taxAddress}
              onChange={(e) => setVatForm({ ...vatForm, taxAddress: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Email nhận Hóa đơn điện tử</label>
            <input
              type="email"
              required
              value={vatForm.invoiceEmail}
              onChange={(e) => setVatForm({ ...vatForm, invoiceEmail: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <Button type="submit" variant="primary">
            Lưu thông tin Hóa đơn VAT
          </Button>
        </form>
      )}

      {tab === 'password' && (
        <form
          onSubmit={handleChangePassword}
          className="max-w-md space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs"
        >
          <h3 className="text-sm font-bold text-slate-900">Đổi mật khẩu đăng nhập</h3>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Mật khẩu hiện tại</label>
            <input
              type="password"
              required
              value={pwForm.currentPassword}
              onChange={(e) => setPwForm({ ...pwForm, currentPassword: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Mật khẩu mới (≥ 6 ký tự)</label>
            <input
              type="password"
              required
              minLength={6}
              value={pwForm.newPassword}
              onChange={(e) => setPwForm({ ...pwForm, newPassword: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Nhập lại mật khẩu mới</label>
            <input
              type="password"
              required
              minLength={6}
              value={pwForm.confirmPassword}
              onChange={(e) => setPwForm({ ...pwForm, confirmPassword: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <Button type="submit" variant="primary">
            Cập nhật mật khẩu
          </Button>
        </form>
      )}
    </div>
  );
};
