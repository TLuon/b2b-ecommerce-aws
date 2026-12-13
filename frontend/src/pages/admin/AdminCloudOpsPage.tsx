import React, { useEffect, useState } from 'react';
import { Activity, AlertTriangle, Database, Play, Terminal } from 'lucide-react';
import { ecosystemApi } from '../../services/ecosystemApi';
import { useAuthStore } from '../../stores/authStore';

interface SagaStepView {
  step: string;
  label: string;
  status: 'SUCCEEDED' | 'FAILED' | 'COMPENSATED' | 'SKIPPED';
}

const SAMPLE_HAPPY_STEPS: SagaStepView[] = [
  { step: 'T0', label: 'ValidateOrderInput (KYB + MOQ)', status: 'SUCCEEDED' },
  { step: 'T1', label: 'CreatePendingOrder (PENDING_SAGA)', status: 'SUCCEEDED' },
  { step: 'T2', label: 'HoldInventoryItems (Optimistic Lock)', status: 'SUCCEEDED' },
  { step: 'T3', label: 'ProcessPaymentOrVietQR (PIVOT)', status: 'SUCCEEDED' },
  { step: 'T4', label: 'CreateShipmentOrders (3 Shops)', status: 'SUCCEEDED' },
  { step: 'T5', label: 'ConfirmOrderAndNotify (EventBridge)', status: 'SUCCEEDED' },
];

const SAMPLE_COMPENSATION_STEPS: SagaStepView[] = [
  { step: 'T0', label: 'ValidateOrderInput', status: 'SUCCEEDED' },
  { step: 'T1', label: 'CreatePendingOrder', status: 'SUCCEEDED' },
  { step: 'T2', label: 'HoldInventoryItems (3 Shops)', status: 'SUCCEEDED' },
  { step: 'T3', label: 'ProcessPaymentOrVietQR (Paid)', status: 'SUCCEEDED' },
  { step: 'T4', label: 'CreateShipmentOrders (SimulatedShipError)', status: 'FAILED' },
  { step: 'C3', label: 'RefundOrUnlockCredit (Hoàn ví / Mở nợ)', status: 'COMPENSATED' },
  { step: 'C2', label: 'ReleaseInventoryHold (Nhả kho 3 shop)', status: 'COMPENSATED' },
  { step: 'C1', label: 'CancelOrder (CANCELLED_COMPENSATED)', status: 'COMPENSATED' },
];

export const AdminCloudOpsPage: React.FC = () => {
  const activeUser = useAuthStore((s) => s.activeUser);
  const [faultMode, setFaultMode] = useState('NONE');
  const [faultMsg, setFaultMsg] = useState<string | null>(null);

  const [sagaOrderId, setSagaOrderId] = useState('O-20261129-0001');
  const [sagaSteps, setSagaSteps] = useState<SagaStepView[]>(SAMPLE_HAPPY_STEPS);
  const [sagaNote, setSagaNote] = useState('Đang hiển thị mẫu Happy Path (T0 -> T5).');

  const [sampleQueries, setSampleQueries] = useState<Array<{ id: string; title: string; query: string }>>([]);
  const [sqlText, setSqlText] = useState(
    "SELECT shop_id, COUNT(order_id) AS total_orders, SUM(total_amount) AS revenue FROM parquet_orders WHERE created_date >= '2026-11-01' GROUP BY shop_id ORDER BY revenue DESC;",
  );
  const [athenaResult, setAthenaResult] = useState<{
    queryExecutionId: string;
    mode: string;
    executionTimeMs: number;
    dataScannedMb: number;
    rowCount: number;
    results: Array<Record<string, unknown>>;
  } | null>(null);
  const [sqlError, setSqlError] = useState<string | null>(null);

  useEffect(() => {
    if (activeUser?.role !== 'PLATFORM_ADMIN') return;
    (async () => {
      try {
        const [fRes, qRes] = await Promise.all([
          ecosystemApi.adminGetFaultInjection(),
          ecosystemApi.adminGetSampleAthenaQueries(),
        ]);
        setFaultMode(fRes.mode);
        setSampleQueries(qRes.queries);
      } catch {
        // ignore
      }
    })();
  }, [activeUser?.user_id, activeUser?.role]);

  if (activeUser?.role !== 'PLATFORM_ADMIN') {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
        Trang Cloud Ops yêu cầu quyền <code>PLATFORM_ADMIN</code>. Hãy chuyển sang <code>u-platform</code> trên{' '}
        <strong>RoleSwitcher</strong>.
      </div>
    );
  }

  const handleToggleFault = async (mode: string) => {
    setFaultMsg(null);
    try {
      const res = await ecosystemApi.adminSetFaultInjection(mode);
      setFaultMode(res.mode);
      setFaultMsg(res.message);
    } catch (e) {
      setFaultMsg(e instanceof Error ? e.message : 'Lỗi cập nhật Chaos Flag');
    }
  };

  const handleFetchSagaTrace = async () => {
    try {
      const res = await ecosystemApi.getSagaTrace(sagaOrderId);
      const mapped: SagaStepView[] = (res.steps || []).map((s, idx) => ({
        step: String(s.step || (s.seq != null ? `S${s.seq}` : `S${idx}`)),
        label: String(s.step_name || s.label || s.step || 'Step'),
        status: (String(s.status || 'SUCCEEDED').toUpperCase() as SagaStepView['status']),
      }));
      if (mapped.length > 0) {
        setSagaSteps(mapped);
        const orderStatus = res.orderStatus || res.status || 'UNKNOWN';
        setSagaNote(`Đọc trace thực tế từ Người A cho đơn ${res.orderId} (${orderStatus}).`);
      }
    } catch {
      setSagaNote(
        `API GET /api/v1/sagas/${sagaOrderId}/trace của Người A chưa sẵn sàng — dùng 2 nút mô phỏng bên cạnh để xem luồng Saga.`,
      );
    }
  };

  const handleRunAthena = async (queryOverride?: string) => {
    const q = queryOverride ?? sqlText;
    if (queryOverride) setSqlText(queryOverride);
    setSqlError(null);
    try {
      const res = await ecosystemApi.adminRunAthenaQuery(q);
      setAthenaResult(res);
    } catch (e) {
      setSqlError(e instanceof Error ? e.message : 'Lỗi thực thi Athena SQL');
    }
  };

  const maxRevenue = athenaResult
    ? Math.max(
        1,
        ...athenaResult.results.map((r) => Number(r.revenue ?? r.gross_revenue ?? r.total_spend ?? r.daily_revenue ?? 0)),
      )
    : 1;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          Cloud Ops — Saga Inspector, Chaos Engineering & Athena Data Lake SQL
        </h1>
        <p className="text-xs text-slate-500">
          Trung tâm trình diễn Điện toán đám mây chịu lỗi cao và Phân tích dữ liệu lớn Serverless
        </p>
      </div>

      {/* 1. Chaos Engineering Fault Injection Panel */}
      <section className="rounded-xl border border-rose-200 bg-rose-50/60 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-5 w-5 text-rose-600" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Bảng Công Tắc Tiêm Lỗi (Chaos Engineering — FAULT_INJECT)
              </h2>
              <p className="text-xs text-slate-600">
                Bật cờ tiêm lỗi để chứng minh Step Functions Saga tự động kích hoạt bù trừ C3 &rarr; C2 &rarr; C1
              </p>
            </div>
          </div>
          <span className="rounded-full bg-slate-900 px-3 py-1 font-mono text-xs font-bold text-white">
            ACTIVE: {faultMode}
          </span>
        </div>

        <div className="mt-3 grid gap-2 sm:grid-cols-4">
          {[
            { mode: 'NONE', label: 'NONE (Bình thường)', desc: 'Saga chạy chuẩn T0 -> T5' },
            { mode: 'HOLD_FAIL', label: 'HOLD_FAIL (Lỗi T2)', desc: 'Kích hoạt C1 hủy đơn' },
            { mode: 'PAYMENT_FAIL', label: 'PAYMENT_FAIL (Lỗi T3)', desc: 'Kích hoạt C2 -> C1' },
            { mode: 'SHIPPING_FAIL', label: 'SHIPPING_FAIL (Lỗi T4)', desc: 'Kích hoạt C3 -> C2 -> C1' },
          ].map((item) => {
            const active = faultMode === item.mode;
            return (
              <button
                key={item.mode}
                type="button"
                onClick={() => handleToggleFault(item.mode)}
                className={`rounded-lg border p-3 text-left text-xs transition ${
                  active
                    ? item.mode === 'NONE'
                      ? 'border-emerald-600 bg-emerald-600 text-white'
                      : 'border-rose-600 bg-rose-600 text-white'
                    : 'border-slate-200 bg-white text-slate-800 hover:bg-slate-50'
                }`}
              >
                <div className="font-mono font-bold">{item.label}</div>
                <div className={`mt-0.5 text-[11px] ${active ? 'text-white/90' : 'text-slate-500'}`}>
                  {item.desc}
                </div>
              </button>
            );
          })}
        </div>
        {faultMsg && <p className="mt-2 text-xs font-medium text-slate-700">{faultMsg}</p>}
      </section>

      {/* 2. Saga Step Functions Inspector */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <Activity className="h-4 w-4 text-emerald-600" />
            Step Functions Saga Inspector (T0–T5 & Bù Trừ C3–C1)
          </h2>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <input
              type="text"
              value={sagaOrderId}
              onChange={(e) => setSagaOrderId(e.target.value)}
              className="rounded border border-slate-300 px-2.5 py-1 font-mono"
            />
            <button
              type="button"
              onClick={handleFetchSagaTrace}
              className="rounded bg-slate-900 px-3 py-1 font-semibold text-white hover:bg-slate-800"
            >
              Truy Vết Đơn
            </button>
            <button
              type="button"
              onClick={() => {
                setSagaSteps(SAMPLE_HAPPY_STEPS);
                setSagaNote('Mẫu Happy Path: Toàn bộ T0 -> T5 xanh lá.');
              }}
              className="rounded border border-emerald-300 bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-800"
            >
              Mẫu Xanh (T0-T5)
            </button>
            <button
              type="button"
              onClick={() => {
                setSagaSteps(SAMPLE_COMPENSATION_STEPS);
                setSagaNote('Mẫu Tiêm Lỗi T4: Tự động kích hoạt bù trừ C3 -> C2 -> C1.');
              }}
              className="rounded border border-rose-300 bg-rose-50 px-2.5 py-1 font-semibold text-rose-800"
            >
              Mẫu Bù Trừ (C3-C1)
            </button>
          </div>
        </div>
        <p className="mt-1 text-xs text-slate-500">{sagaNote}</p>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          {sagaSteps.map((s, idx) => {
            const colorCls =
              s.status === 'SUCCEEDED'
                ? 'border-emerald-300 bg-emerald-50 text-emerald-900'
                : s.status === 'FAILED'
                  ? 'border-rose-400 bg-rose-100 text-rose-900'
                  : 'border-amber-400 bg-amber-50 text-amber-900';
            return (
              <React.Fragment key={`${s.step}-${idx}`}>
                <div className={`rounded-lg border px-3 py-2 text-xs ${colorCls}`}>
                  <div className="font-mono font-bold">
                    {s.step} · {s.status}
                  </div>
                  <div className="text-[11px]">{s.label}</div>
                </div>
                {idx < sagaSteps.length - 1 && <span className="text-slate-400 font-bold">&rarr;</span>}
              </React.Fragment>
            );
          })}
        </div>
      </section>

      {/* 3. Serverless Athena SQL Console */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <Database className="h-4 w-4 text-indigo-600" />
            Amazon Athena Serverless SQL Console (S3 Data Lake Parquet)
          </h2>
          <div className="flex flex-wrap gap-1.5 text-xs">
            {sampleQueries.map((sq) => (
              <button
                key={sq.id}
                type="button"
                onClick={() => handleRunAthena(sq.query)}
                className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 font-medium text-indigo-800 hover:bg-indigo-100"
              >
                {sq.title}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-3 space-y-2">
          <div className="relative">
            <Terminal className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
            <textarea
              rows={3}
              value={sqlText}
              onChange={(e) => setSqlText(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-slate-950 pl-9 pr-3 py-2.5 font-mono text-xs text-emerald-300 focus:outline-none"
            />
          </div>
          <button
            type="button"
            onClick={() => handleRunAthena()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Play className="h-3.5 w-3.5" />
            Chạy Truy Vấn Athena SQL
          </button>
        </div>

        {sqlError && (
          <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {sqlError}
          </div>
        )}

        {athenaResult && (
          <div className="mt-4 space-y-4">
            <div className="flex flex-wrap gap-4 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
              <span>
                Execution ID: <strong className="font-mono">{athenaResult.queryExecutionId}</strong>
              </span>
              <span>
                Mode: <strong>{athenaResult.mode}</strong>
              </span>
              <span>
                Thời gian: <strong>{athenaResult.executionTimeMs} ms</strong>
              </span>
              <span>
                Quét dữ liệu: <strong>{athenaResult.dataScannedMb} MB</strong>
              </span>
            </div>

            {athenaResult.results.length > 0 && (
              <>
                {/* Visual bar chart when numeric metrics exist */}
                <div className="space-y-2">
                  {athenaResult.results.map((row, idx) => {
                    const label = String(row.shop_id ?? row.company_id ?? row.created_date ?? `Row ${idx + 1}`);
                    const val = Number(
                      row.revenue ?? row.gross_revenue ?? row.total_spend ?? row.daily_revenue ?? 0,
                    );
                    if (!val) return null;
                    const widthPct = Math.max(4, Math.round((val / maxRevenue) * 100));
                    return (
                      <div key={label} className="text-xs">
                        <div className="flex justify-between font-medium">
                          <span>{label}</span>
                          <span>{val.toLocaleString('vi-VN')} đ</span>
                        </div>
                        <div className="mt-1 h-2.5 w-full rounded-full bg-slate-100">
                          <div className="h-full rounded-full bg-indigo-600" style={{ width: `${widthPct}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                      <tr>
                        {Object.keys(athenaResult.results[0]).map((col) => (
                          <th key={col} className="px-3 py-2 font-mono">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {athenaResult.results.map((row, rIdx) => (
                        <tr key={rIdx}>
                          {Object.values(row).map((v, cIdx) => (
                            <td key={cIdx} className="px-3 py-2 font-mono">
                              {typeof v === 'number' ? v.toLocaleString('vi-VN') : String(v ?? '')}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        )}
      </section>
    </div>
  );
};
