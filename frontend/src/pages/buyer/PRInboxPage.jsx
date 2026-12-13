import React, { useEffect, useState } from 'react'
import { CheckCircle2, ClipboardCheck, XCircle } from 'lucide-react'
import { api, formatVND } from '../../services/api'
import { useAppStore } from '../../stores/useAppStore'

export default function PRInboxPage() {
  const { currentUser, openCheckoutWithOrder } = useAppStore()
  const [prs, setPrs] = useState([])
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const companyId = currentUser?.companyId === 'PLATFORM' ? undefined : currentUser?.companyId
  const canApprove = currentUser?.role === 'APPROVER' || currentUser?.role === 'COMP_ADMIN'

  const loadPRs = () => {
    setLoading(true)
    api
      .listPRs(companyId)
      .then((d) => setPrs(d.purchaseRequests || []))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    loadPRs()
  }, [companyId])

  const handleApprove = async (prId) => {
    setError('')
    setMessage('')
    try {
      const res = await api.approvePR(prId, currentUser.userId, 'Đã phê duyệt ngân sách')
      const oid = res.sagaResult?.orderId
      setMessage(
        `Đã duyệt ${prId} → Saga tạo đơn ${oid} (${res.sagaResult?.orderStatus}).`
      )
      loadPRs()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleReject = async (prId) => {
    setError('')
    setMessage('')
    try {
      await api.rejectPR(prId, currentUser.userId, 'Chưa phù hợp kế hoạch mua sắm')
      setMessage(`Đã từ chối yêu cầu ${prId}.`)
      loadPRs()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Hộp Thư Phê Duyệt Nội Bộ (PR Inbox)</h1>
          <p className="text-sm text-slate-500">
            Dành cho <code>APPROVER</code> xem xét các đơn hàng vượt hạn mức <code>auto_approve_limit</code> và kích hoạt Saga.
          </p>
        </div>
        <span
          className={`rounded-full px-3 py-1 text-xs font-bold ${
            canApprove ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
          }`}
        >
          Vai trò hiện tại: {currentUser?.role} {canApprove ? '(Có quyền duyệt)' : '(Chỉ xem)'}
        </span>
      </div>

      {message && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm font-medium text-emerald-800">
          {message}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm font-medium text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Đang tải danh sách PR...</div>
      ) : prs.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <ClipboardCheck className="mx-auto h-10 w-10 text-slate-300" />
          <p className="mt-2 text-sm text-slate-500">
            Chưa có yêu cầu mua hàng nào. Hãy dùng vai trò <code>REQUESTER</code> (Sao Việt — hạn mức 5 triệu) đặt đơn &gt; 5 triệu để tạo PR.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {prs.map((pr) => (
            <div
              key={pr.pr_id}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-bold text-slate-900">{pr.pr_id}</span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                        pr.status === 'PENDING_APPROVAL'
                          ? 'bg-amber-100 text-amber-800'
                          : pr.status === 'APPROVED'
                          ? 'bg-emerald-100 text-emerald-800'
                          : 'bg-red-100 text-red-800'
                      }`}
                    >
                      {pr.status}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-slate-600">
                    Người đề xuất: <strong>{pr.requester_name}</strong> ({pr.company_name}) · Thanh toán:{' '}
                    <strong>{pr.payment_method}</strong>
                  </div>
                  {pr.note && <div className="mt-1 text-xs italic text-slate-500">“{pr.note}”</div>}
                </div>

                <div className="text-right">
                  <div className="text-lg font-extrabold text-blue-700">
                    {formatVND(pr.grand_total)}
                  </div>
                  <div className="text-xs text-slate-500">
                    {(pr.shop_groups || []).length} cửa hàng · gồm VAT 10%
                  </div>
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                <div className="text-xs text-slate-500">
                  {pr.order_id && (
                    <button
                      onClick={() => openCheckoutWithOrder(pr.order_id)}
                      className="font-semibold text-blue-600 underline"
                    >
                      Xem đơn hàng &amp; Saga Trace: {pr.order_id}
                    </button>
                  )}
                </div>

                {pr.status === 'PENDING_APPROVAL' && canApprove && (
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleReject(pr.pr_id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-bold text-red-700 hover:bg-red-100"
                    >
                      <XCircle className="h-4 w-4" />
                      Từ chối
                    </button>
                    <button
                      onClick={() => handleApprove(pr.pr_id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      Phê duyệt &amp; Chạy Saga
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
