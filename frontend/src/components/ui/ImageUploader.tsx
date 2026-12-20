import React, { useRef, useState } from 'react';
import { Upload, Loader2, CheckCircle2, AlertCircle } from 'lucide-react';

interface ImageUploaderProps {
  label?: string;
  category?: 'products' | 'shops' | 'campaigns' | 'misc';
  value?: string;
  onUploaded: (url: string) => void;
}

export const ImageUploader: React.FC<ImageUploaderProps> = ({
  label = 'Tải ảnh lên (PNG/JPG/WEBP, tối đa 5MB)',
  category = 'products',
  value,
  onUploaded,
}) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFile = async (file: File) => {
    setError(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append('file', file);
      form.append('category', category);
      const token =
        typeof window !== 'undefined' ? window.sessionStorage.getItem('officehub_access_token') : null;
      const headers: Record<string, string> = {};
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
      const res = await fetch('/api/v1/uploads/image', {
        method: 'POST',
        headers,
        body: form,
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || 'Upload ảnh thất bại');
      }
      const data = await res.json();
      onUploaded(data.url);
    } catch (err: any) {
      setError(err?.message || 'Lỗi tải ảnh');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-2">
      <label className="block text-xs font-semibold text-slate-700">{label}</label>
      <div className="flex items-center gap-4">
        <div
          onClick={() => inputRef.current?.click()}
          className="flex h-24 w-24 shrink-0 cursor-pointer items-center justify-center overflow-hidden rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 transition hover:border-[#EE4D2D] hover:bg-orange-50/40"
        >
          {value ? (
            <img src={value} alt="Preview" className="h-full w-full object-cover" />
          ) : uploading ? (
            <Loader2 className="h-6 w-6 animate-spin text-[#EE4D2D]" />
          ) : (
            <Upload className="h-6 w-6 text-slate-400" />
          )}
        </div>
        <div className="flex-1 space-y-1.5">
          <input
            ref={inputRef}
            type="file"
            accept=".png,.jpg,.jpeg,.webp"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) handleFile(file);
            }}
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => inputRef.current?.click()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
            {uploading ? 'Đang tải...' : 'Chọn ảnh từ máy'}
          </button>
          {value && !error && (
            <p className="flex items-center gap-1 text-[11px] text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" /> Đã lưu: <span className="truncate font-mono">{value}</span>
            </p>
          )}
          {error && (
            <p className="flex items-center gap-1 text-[11px] text-rose-600">
              <AlertCircle className="h-3.5 w-3.5" /> {error}
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
