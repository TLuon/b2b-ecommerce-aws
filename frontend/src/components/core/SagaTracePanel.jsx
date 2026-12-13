import React from 'react'
import { AlertTriangle, CheckCircle2, Clock, RotateCcw, XCircle } from 'lucide-react'

const STATUS_STYLE = {
  SUCCEEDED: {
    badge: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    icon: CheckCircle2,
    iconColor: 'text-emerald-600',
  },
  WAITING: {
    badge: 'bg-amber-100 text-amber-800 border-amber-200',
    icon: Clock,
    iconColor: 'text-amber-600',
  },
  FAILED: {
    badge: 'bg-red-100 text-red-800 border-red-200',
    icon: XCircle,
    iconColor: 'text-red-600',
  },
  COMPENSATED: {
    badge: 'bg-orange-100 text-orange-800 border-orange-200',
    icon: RotateCcw,
    iconColor: 'text-orange-600',
  },
  MANUAL_RECOVERY: {
    badge: 'bg-purple-100 text-purple-800 border-purple-200',
    icon: AlertTriangle,
    iconColor: 'text-purple-600',
  },
}

export default function SagaTracePanel({ trace, orderStatus }) {
  if (!trace || trace.length === 0) return null

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-slate-900">
            Saga Execution Inspector (Step Functions Trace)
          </h3>
          <p className="text-xs text-slate-500">
            Đọc trực tiếp từ bảng <code>oh-dev-Saga_Execution_Logs</code>
          </p>
        </div>
        {orderStatus && (
          <span
            className={`rounded-full px-2.5 py-1 text-xs font-bold ${
              orderStatus === 'CONFIRMED'
                ? 'bg-emerald-100 text-emerald-800'
                : orderStatus === 'AWAITING_PAYMENT'
                ? 'bg-amber-100 text-amber-800'
                : 'bg-red-100 text-red-800'
            }`}
          >
            {orderStatus}
          </span>
        )}
      </div>

      <div className="space-y-2">
        {trace.map((step) => {
          const cfg = STATUS_STYLE[step.status] || STATUS_STYLE.SUCCEEDED
          const Icon = cfg.icon
          return (
            <div
              key={`${step.seq}-${step.step_name}`}
              className="flex items-start justify-between gap-3 rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs"
            >
              <div className="flex items-start gap-2.5">
                <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${cfg.iconColor}`} />
                <div>
                  <div className="font-semibold text-slate-900">
                    #{step.seq} {step.step_name}
                  </div>
                  {step.error && (
                    <div className="mt-0.5 text-red-700">
                      {step.error.Error}: {step.error.Cause}
                    </div>
                  )}
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <span className="text-slate-400">{step.duration_ms}ms</span>
                <span className={`rounded border px-2 py-0.5 font-semibold ${cfg.badge}`}>
                  {step.status}
                </span>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
