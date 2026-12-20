"""
API Group 2: Internal Purchase Request (PR) Approval Workflow.
Endpoints:
- POST /api/v1/purchase-requests
- GET  /api/v1/purchase-requests
- POST /api/v1/purchase-requests/{pr_id}/approve
- POST /api/v1/purchase-requests/{pr_id}/reject
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.common.db import get_db
from backend.common.pricing import PricingError, calculate_cart_pricing
from backend.common.runtime_state import FAULT_INJECTION_STATE
from backend.saga.orchestrator import start_checkout_saga

router = APIRouter(prefix="/api/v1", tags=["Purchase Requests (PR)"])


class PRItemInput(BaseModel):
    skuCode: str
    qty: int = Field(..., gt=0)
    warehouseId: Optional[str] = None


class CreatePRRequest(BaseModel):
    companyId: str
    requesterUserId: str
    items: List[PRItemInput]
    paymentMethod: str = "NET30"
    shippingAddress: str = ""
    note: str = ""
    voucherCodes: Optional[List[str]] = None


class ApprovePRRequest(BaseModel):
    approverUserId: str
    comment: str = ""


class RejectPRRequest(BaseModel):
    approverUserId: str
    reason: str = "Không phù hợp ngân sách"


@router.post("/purchase-requests")
def create_purchase_request(req: CreatePRRequest):
    """Create a Purchase Request (PR) when order total exceeds requester's auto_approve_limit."""
    db = get_db()
    requester = db.get_item(
        "B2B_Users",
        {"pk": f"COMP#{req.companyId}", "sk": f"USER#{req.requesterUserId}"},
    )
    if not requester:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy nhân sự {req.requesterUserId}.")

    company = db.get_item("B2B_Companies", {"pk": f"COMP#{req.companyId}", "sk": "PROFILE"})
    if not company or company.get("kyb_status") != "VERIFIED":
        raise HTTPException(status_code=403, detail="Doanh nghiệp chưa được duyệt KYB.")

    try:
        cart = calculate_cart_pricing(
            items=[i.model_dump() for i in req.items],
            company_id=req.companyId,
            voucher_codes=req.voucherCodes,
            db=db,
        )
    except PricingError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": exc.code, "message": exc.message, **exc.details},
        ) from exc

    now = int(time.time())
    pr_id = f"PR-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    record = {
        "pk": f"COMP#{req.companyId}",
        "sk": f"PR#{pr_id}",
        "pr_id": pr_id,
        "company_id": req.companyId,
        "company_name": company["name"],
        "requester_user_id": req.requesterUserId,
        "requester_name": requester["full_name"],
        "auto_approve_limit": requester.get("auto_approve_limit"),
        "payment_method": req.paymentMethod.upper(),
        "shipping_address": req.shippingAddress or company.get("address", ""),
        "note": req.note,
        "items": [i.model_dump() for i in req.items],
        "voucher_codes": req.voucherCodes or [],
        "shop_groups": cart["shopGroups"],
        "subtotal": cart["subtotal"],
        "vat_amount": cart["vatAmount"],
        "grand_total": cart["grandTotal"],
        "status": "PENDING_APPROVAL",
        "order_id": None,
        "approved_by": None,
        "created_at": now,
        "updated_at": now,
    }
    db.put_item("Purchase_Requests", record)
    return {"purchaseRequest": record}


@router.get("/purchase-requests")
def list_purchase_requests(
    companyId: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
):
    """List PRs for Approver Inbox."""
    db = get_db()
    if companyId:
        prs = db.query("Purchase_Requests", pk=f"COMP#{companyId}", sk_prefix="PR#")
    else:
        prs = db.scan("Purchase_Requests")

    if status:
        prs = [p for p in prs if p.get("status") == status]

    prs.sort(key=lambda x: int(x.get("created_at", 0)), reverse=True)
    return {"purchaseRequests": prs, "count": len(prs)}


@router.post("/purchase-requests/{pr_id}/approve")
def approve_purchase_request(pr_id: str, req: ApprovePRRequest):
    """APPROVER approves PR and automatically triggers Step Functions Checkout Saga."""
    db = get_db()
    matches = db.scan("Purchase_Requests", filter_fn=lambda p: p.get("pr_id") == pr_id)
    if not matches:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy yêu cầu mua hàng {pr_id}.")

    pr = matches[0]
    company_id = pr["company_id"]

    approver = db.get_item(
        "B2B_Users",
        {"pk": f"COMP#{company_id}", "sk": f"USER#{req.approverUserId}"},
    )
    if not approver or approver.get("role") not in ("APPROVER", "COMP_ADMIN"):
        raise HTTPException(
            status_code=403,
            detail="Chỉ người dùng có vai trò APPROVER hoặc COMP_ADMIN mới được phê duyệt PR.",
        )

    if pr.get("status") != "PENDING_APPROVAL":
        raise HTTPException(
            status_code=409,
            detail=f"PR {pr_id} đang ở trạng thái {pr.get('status')}, không thể duyệt lại.",
        )

    saga_res = start_checkout_saga(
        company_id=company_id,
        user_id=req.approverUserId,
        items=pr["items"],
        payment_method=pr["payment_method"],
        shipping_address=pr.get("shipping_address", ""),
        voucher_codes=pr.get("voucher_codes") or [],
        idempotency_key=f"PR-APPROVE-{pr_id}",
        db=db,
        fault_injection=FAULT_INJECTION_STATE,
    )

    now = int(time.time())
    new_pr_status = "APPROVED" if saga_res.get("ok") else "APPROVAL_SAGA_FAILED"
    updated_pr = db.update_item(
        "Purchase_Requests",
        {"pk": pr["pk"], "sk": pr["sk"]},
        {
            "status": new_pr_status,
            "approved_by": req.approverUserId,
            "approver_name": approver["full_name"],
            "approver_comment": req.comment,
            "order_id": saga_res.get("orderId"),
            "approved_at": now,
        },
    )

    from backend.api.profile_notifications import push_buyer_notification

    push_buyer_notification(
        company_id,
        title=f"Yêu cầu mua hàng {pr_id} đã được phê duyệt",
        message=(
            f"{approver['full_name']} đã duyệt PR {pr_id}. "
            f"Mã đơn hàng: {saga_res.get('orderId') or 'Đang xử lý'}."
        ),
        notif_type="PR_APPROVED",
        ref_id=pr_id,
    )

    return {
        "purchaseRequest": updated_pr,
        "sagaResult": saga_res,
    }


@router.post("/purchase-requests/{pr_id}/reject")
def reject_purchase_request(pr_id: str, req: RejectPRRequest):
    """APPROVER rejects PR."""
    db = get_db()
    matches = db.scan("Purchase_Requests", filter_fn=lambda p: p.get("pr_id") == pr_id)
    if not matches:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy yêu cầu mua hàng {pr_id}.")

    pr = matches[0]
    company_id = pr["company_id"]
    approver = db.get_item(
        "B2B_Users",
        {"pk": f"COMP#{company_id}", "sk": f"USER#{req.approverUserId}"},
    )
    if not approver or approver.get("role") not in ("APPROVER", "COMP_ADMIN"):
        raise HTTPException(status_code=403, detail="Không đủ quyền từ chối PR.")

    if pr.get("status") != "PENDING_APPROVAL":
        raise HTTPException(status_code=409, detail=f"PR {pr_id} đang ở trạng thái {pr.get('status')}.")

    updated_pr = db.update_item(
        "Purchase_Requests",
        {"pk": pr["pk"], "sk": pr["sk"]},
        {
            "status": "REJECTED",
            "approved_by": req.approverUserId,
            "reject_reason": req.reason,
        },
    )
    from backend.api.profile_notifications import push_buyer_notification

    push_buyer_notification(
        company_id,
        title=f"Yêu cầu mua hàng {pr_id} bị từ chối",
        message=f"Lý do từ chối: {req.reason or 'Không đạt tiêu chuẩn phê duyệt.'}",
        notif_type="PR_REJECTED",
        ref_id=pr_id,
    )
    return {"purchaseRequest": updated_pr}
