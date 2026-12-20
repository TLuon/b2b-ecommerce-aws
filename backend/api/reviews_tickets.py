"""Post-sale Product Reviews (1-5 stars) & Maker-Checker Support Tickets API (FR-65..67, TC-14)."""

from __future__ import annotations

import time
import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, Role, get_current_user, require_roles
from backend.common.contracts import WalletRefundRequest, refund_wallet_contract
from backend.common.errors import (
    ForbiddenError,
    NotFoundError,
    OptimisticLockConflictError,
    ValidationError,
)
from backend.database.client import BaseDatabaseClient, get_db

router = APIRouter(prefix="/api/v1", tags=["Reviews & Support Tickets"])

_BUYER_ROLES = {Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN}


class CreateReviewRequest(BaseModel):
    sku_code: str = Field(alias="skuCode", min_length=1)
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=1, max_length=2000)

    model_config = {"populate_by_name": True}


class CreateSupportTicketRequest(BaseModel):
    shop_id: str = Field(alias="shopId", min_length=1)
    type: Literal["DISPUTE_COMPLAINT", "DAMAGED_GOODS", "MISSING_ITEMS", "OTHER"] = "DISPUTE_COMPLAINT"
    description: str = Field(min_length=5, max_length=2000)
    evidence_image_url: str | None = Field(default=None, alias="evidenceImageUrl")
    requested_refund_amount: int = Field(default=0, alias="requestedRefundAmount", ge=0)

    model_config = {"populate_by_name": True}


class ShopRespondTicketRequest(BaseModel):
    shop_response: str = Field(alias="shopResponse", min_length=1, max_length=2000)
    agree_to_refund: bool = Field(default=True, alias="agreeToRefund")

    model_config = {"populate_by_name": True}


class AdminResolveTicketRequest(BaseModel):
    decision: Literal["APPROVE_REFUND", "REJECT"]
    approved_refund_amount: int = Field(default=0, alias="approvedRefundAmount", ge=0)
    admin_note: str = Field(default="", alias="adminNote", max_length=2000)

    model_config = {"populate_by_name": True}


def create_product_review(
    order_id: str,
    payload: CreateReviewRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Allow verified order buyer to rate a purchased SKU 1-5 stars."""
    if user.role not in _BUYER_ROLES:
        raise ForbiddenError("Only buyer company members can submit product reviews")

    comment = payload.comment.strip()
    if not comment:
        raise ValidationError("Review comment cannot be blank")

    client = db or get_db()
    order = client.get_item("B2B_Orders", f"ORDER#{order_id}", "META")
    if order is None:
        raise NotFoundError(f"Order '{order_id}' not found", details={"orderId": order_id})
    if order.get("company_id") != user.company_id:
        raise ForbiddenError("Cannot review an order belonging to another company")
    if order.get("order_status") != "DELIVERED":
        raise ValidationError(
            f"Reviews are only allowed for DELIVERED orders (current status={order.get('order_status')})",
            details={"orderId": order_id, "orderStatus": order.get("order_status")},
        )

    sku_code = payload.sku_code.strip().upper()
    product = client.get_item("Products_Catalog", f"PROD#{sku_code}", f"SKU#{sku_code}")
    if product is None:
        raise NotFoundError(f"Product SKU '{sku_code}' not found", details={"skuCode": sku_code})
    order_shops = order.get("shop_ids") or []
    if order_shops and product.get("shop_id") not in order_shops:
        raise ValidationError(
            f"Product '{sku_code}' belongs to shop '{product.get('shop_id')}' which is not in order '{order_id}'",
            details={"skuCode": sku_code, "productShopId": product.get("shop_id"), "orderShops": order_shops},
        )

    now = int(time.time())
    review: dict[str, Any] = {
        "pk": f"REVIEW#{sku_code}",
        "sk": f"COMP#{user.company_id}#{order_id}",
        "record_type": "PRODUCT_REVIEW",
        "sku_code": sku_code,
        "shop_id": product["shop_id"],
        "order_id": order_id,
        "company_id": user.company_id,
        "reviewer_user_id": user.user_id,
        "rating": int(payload.rating),
        "comment": comment,
        "created_at": now,
    }
    client.put_item("Support_Tickets", review)
    return review


def list_product_reviews(
    sku_code: str,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """List reviews and compute average star rating for a SKU."""
    client = db or get_db()
    norm_sku = sku_code.strip().upper()
    reviews = client.query("Support_Tickets", f"REVIEW#{norm_sku}", sk_prefix="COMP#", ascending=False)
    count = len(reviews)
    avg = round(sum(int(r.get("rating", 0)) for r in reviews) / count, 1) if count > 0 else 0.0
    return {
        "skuCode": norm_sku,
        "reviewCount": count,
        "averageRating": avg,
        "reviews": reviews,
    }


def create_support_ticket(
    order_id: str,
    payload: CreateSupportTicketRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Create a post-sale dispute ticket for an order owned by the buyer's company."""
    if user.role not in _BUYER_ROLES:
        raise ForbiddenError("Only buyer company members can open support tickets")

    client = db or get_db()
    order = client.get_item("B2B_Orders", f"ORDER#{order_id}", "META")
    if order is None:
        raise NotFoundError(f"Order '{order_id}' not found", details={"orderId": order_id})
    if order.get("company_id") != user.company_id:
        raise ForbiddenError("Cannot open a support ticket for another company's order")

    shop_id = payload.shop_id.strip()
    order_shops = order.get("shop_ids") or []
    if order_shops and shop_id not in order_shops:
        raise ValidationError(
            f"Shop '{shop_id}' is not part of order '{order_id}'",
            details={"shopId": shop_id, "orderShops": order_shops},
        )

    description = payload.description.strip()
    if len(description) < 5:
        raise ValidationError("Ticket description must contain at least 5 non-space characters")

    now = int(time.time())
    ticket_id = f"TCK-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    ticket: dict[str, Any] = {
        "pk": f"TICKET#{ticket_id}",
        "sk": "META",
        "record_type": "SUPPORT_TICKET",
        "ticket_id": ticket_id,
        "order_id": order_id,
        "shop_id": shop_id,
        "company_id": user.company_id,
        "created_by": user.user_id,
        "type": payload.type,
        "description": description,
        "evidence_image_url": payload.evidence_image_url,
        "requested_refund_amount": int(payload.requested_refund_amount),
        "approved_refund_amount": 0,
        "shop_response": None,
        "agree_to_refund": None,
        "admin_note": None,
        "status": "OPEN",
        "version": 1,
        "created_at": now,
    }
    client.put_item("Support_Tickets", ticket, if_not_exists=True)
    return ticket


def list_support_tickets(
    user: CurrentUser,
    *,
    status: str | None = None,
    db: BaseDatabaseClient | None = None,
) -> list[dict[str, Any]]:
    """List support tickets scoped strictly to caller's role (Buyer, Shop, or Platform Admin)."""
    client = db or get_db()
    filters: dict[str, Any] = {"record_type": "SUPPORT_TICKET"}
    if status:
        filters["status"] = status.strip().upper()

    if user.role in _BUYER_ROLES:
        filters["company_id"] = user.company_id
    elif user.role == Role.SHOP_OWNER:
        filters["shop_id"] = user.shop_id
    elif user.role != Role.PLATFORM_ADMIN:
        raise ForbiddenError("Unauthorized role to view support tickets")

    tickets = client.scan("Support_Tickets", filters=filters)
    tickets.sort(key=lambda t: int(t.get("created_at") or 0), reverse=True)
    return tickets


def shop_respond_ticket(
    shop_id: str,
    ticket_id: str,
    payload: ShopRespondTicketRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Allow the shop named in the dispute ticket to submit its explanation."""
    if user.role != Role.SHOP_OWNER or user.shop_id != shop_id:
        raise ForbiddenError(
            f"Only SHOP_OWNER of '{shop_id}' can respond to this ticket",
            details={"shopId": shop_id},
        )

    client = db or get_db()
    ticket = client.get_item("Support_Tickets", f"TICKET#{ticket_id}", "META")
    if ticket is None or ticket.get("record_type") != "SUPPORT_TICKET":
        raise NotFoundError(f"Support ticket '{ticket_id}' not found", details={"ticketId": ticket_id})
    if ticket.get("shop_id") != shop_id:
        raise ForbiddenError("Ticket does not belong to this shop")
    if ticket.get("status") in ("RESOLVED", "REJECTED"):
        raise OptimisticLockConflictError(f"Ticket '{ticket_id}' is already closed ({ticket.get('status')})")

    shop_response = payload.shop_response.strip()
    if not shop_response:
        raise ValidationError("shopResponse cannot be blank")

    current_version = int(ticket.get("version", 1))
    updated = client.update_item_with_version(
        "Support_Tickets",
        f"TICKET#{ticket_id}",
        "META",
        {
            "shop_response": shop_response,
            "agree_to_refund": bool(payload.agree_to_refund),
            "status": "SHOP_RESPONDED",
            "responded_by": user.user_id,
            "responded_at": int(time.time()),
        },
        expected_version=current_version,
    )
    return updated


def admin_resolve_ticket(
    ticket_id: str,
    payload: AdminResolveTicketRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Maker-Checker arbitration by Platform Admin: instant Wallet refund (C2) + Shop settlement deduction."""
    if user.role != Role.PLATFORM_ADMIN:
        raise ForbiddenError("Only PLATFORM_ADMIN can arbitrate and resolve support tickets")

    client = db or get_db()
    ticket = client.get_item("Support_Tickets", f"TICKET#{ticket_id}", "META")
    if ticket is None or ticket.get("record_type") != "SUPPORT_TICKET":
        raise NotFoundError(f"Support ticket '{ticket_id}' not found", details={"ticketId": ticket_id})
    if ticket.get("status") in ("RESOLVED", "REJECTED"):
        raise OptimisticLockConflictError(
            f"Ticket '{ticket_id}' has already been finalized ({ticket.get('status')})",
            details={"ticketId": ticket_id, "status": ticket.get("status")},
        )

    now = int(time.time())
    wallet_refund_info: dict[str, Any] | None = None
    settlement_adjustment: dict[str, Any] | None = None
    approved_amount = int(payload.approved_refund_amount)
    admin_note = payload.admin_note.strip()
    current_version = int(ticket.get("version", 1))

    if payload.decision == "APPROVE_REFUND":
        if approved_amount <= 0:
            raise ValidationError("approvedRefundAmount must be > 0 when decision is APPROVE_REFUND")

        # Financial guardrail: approved refund cannot exceed the order's total_amount
        order = client.get_item("B2B_Orders", f"ORDER#{ticket['order_id']}", "META")
        if order is not None and order.get("total_amount") is not None:
            order_total = int(order["total_amount"])
            if approved_amount > order_total:
                raise ValidationError(
                    f"Approved refund ({approved_amount:,} VND) cannot exceed order total ({order_total:,} VND)",
                    details={"approvedRefundAmount": approved_amount, "orderTotal": order_total},
                )

        # Lock ticket transition atomically via Optimistic Locking to prevent duplicate deductions
        locked_ticket = client.update_item_with_version(
            "Support_Tickets",
            f"TICKET#{ticket_id}",
            "META",
            {
                "status": "RESOLVED",
                "approved_refund_amount": approved_amount,
                "admin_note": admin_note,
                "resolved_by": user.user_id,
                "resolved_at": now,
            },
            expected_version=current_version,
        )

        # 1. Credit buyer's OfficeHub Wallet instantly via Contract C2 (idempotent)
        refund_res = refund_wallet_contract(
            WalletRefundRequest(
                company_id=ticket["company_id"],
                order_id=ticket["order_id"],
                amount=approved_amount,
                idempotency_key=f"TICKET_REFUND#{ticket_id}",
                reason=f"Bồi thường khiếu nại {ticket_id}: {admin_note or 'Admin duyệt hoàn tiền'}",
            )
        )
        wallet_refund_info = refund_res.model_dump()
        ticket = client.update_item_with_version(
            "Support_Tickets",
            f"TICKET#{ticket_id}",
            "META",
            {"refund_txn_id": refund_res.txn_id},
            expected_version=int(locked_ticket["version"]),
        )

        # 2. Deduct approved compensation from Shop_Settlements if settlement exists
        settlement = client.get_item(
            "Shop_Settlements",
            f"SHOP#{ticket['shop_id']}",
            f"SETTLE#{ticket['order_id']}",
        )
        if settlement is not None:
            prev_deduction = int(settlement.get("dispute_deduction") or 0)
            new_deduction = prev_deduction + approved_amount
            gross = int(settlement.get("gross_amount") or 0)
            commission = int(settlement.get("commission_amount") or 0)
            new_net = max(0, gross - commission - new_deduction)
            settlement["dispute_deduction"] = new_deduction
            settlement["net_payout"] = new_net
            settlement["updated_at"] = now
            client.put_item("Shop_Settlements", settlement)
            settlement_adjustment = {
                "shopId": ticket["shop_id"],
                "orderId": ticket["order_id"],
                "deductedAmount": approved_amount,
                "totalDisputeDeduction": new_deduction,
                "newNetPayout": new_net,
            }
    else:
        ticket = client.update_item_with_version(
            "Support_Tickets",
            f"TICKET#{ticket_id}",
            "META",
            {
                "status": "REJECTED",
                "approved_refund_amount": 0,
                "admin_note": admin_note,
                "resolved_by": user.user_id,
                "resolved_at": now,
            },
            expected_version=current_version,
        )

    from backend.api.profile_notifications import push_buyer_notification

    if payload.decision == "APPROVE_REFUND":
        push_buyer_notification(
            str(ticket.get("company_id") or ""),
            title=f"Khiếu nại {ticket_id} đã được duyệt hoàn tiền",
            message=f"Admin Sàn đã hoàn {int(ticket.get('approved_refund_amount', 0)):,}đ vào Ví OfficeHub cho đơn {ticket.get('order_id')}.",
            notif_type="RMA_REFUNDED",
            ref_id=ticket_id,
            db=client,
        )
    else:
        push_buyer_notification(
            str(ticket.get("company_id") or ""),
            title=f"Khiếu nại {ticket_id} đã có kết quả xử lý",
            message=f"Admin Sàn đã từ chối yêu cầu hoàn tiền cho đơn {ticket.get('order_id')}. Ghi chú: {admin_note}",
            notif_type="RMA_REJECTED",
            ref_id=ticket_id,
            db=client,
        )

    return {
        "ticket": ticket,
        "walletRefund": wallet_refund_info,
        "settlementAdjustment": settlement_adjustment,
        "message": (
            f"Đã duyệt bồi thường {approved_amount:,}đ vào Ví OfficeHub của {ticket['company_id']}."
            if payload.decision == "APPROVE_REFUND"
            else f"Đã từ chối ticket khiếu nại {ticket_id}."
        ),
    }


# ----------------------------------------------------------------------
# REST API Endpoints
# ----------------------------------------------------------------------
@router.post("/orders/{order_id}/reviews", status_code=201)
def api_create_review(
    order_id: str,
    payload: CreateReviewRequest,
    user: CurrentUser = Depends(require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)),
) -> dict[str, Any]:
    review = create_product_review(order_id, payload, user)
    return {"review": review, "message": "Cảm ơn bạn đã đánh giá sản phẩm."}


@router.get("/products/{sku_code}/reviews")
def api_list_product_reviews(sku_code: str) -> dict[str, Any]:
    return list_product_reviews(sku_code)


@router.post("/orders/{order_id}/support-tickets", status_code=201)
def api_create_ticket(
    order_id: str,
    payload: CreateSupportTicketRequest,
    user: CurrentUser = Depends(require_roles(Role.REQUESTER, Role.APPROVER, Role.ACCOUNTANT, Role.COMP_ADMIN)),
) -> dict[str, Any]:
    ticket = create_support_ticket(order_id, payload, user)
    return {
        "ticketId": ticket["ticket_id"],
        "status": ticket["status"],
        "ticket": ticket,
        "message": "Đã gửi ticket khiếu nại thành công. Cửa hàng và Quản trị sàn đã nhận thông báo.",
    }


@router.get("/support-tickets")
def api_list_tickets(
    status: str | None = Query(default=None),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    items = list_support_tickets(user, status=status)
    return {"count": len(items), "tickets": items}


@router.patch("/shops/{shop_id}/support-tickets/{ticket_id}/respond")
def api_shop_respond_ticket(
    shop_id: str,
    ticket_id: str,
    payload: ShopRespondTicketRequest,
    user: CurrentUser = Depends(require_roles(Role.SHOP_OWNER)),
) -> dict[str, Any]:
    updated = shop_respond_ticket(shop_id, ticket_id, payload, user)
    return {"ticket": updated, "message": "Đã ghi nhận giải trình từ cửa hàng."}


@router.patch("/admin/support-tickets/{ticket_id}/resolve")
def api_admin_resolve_ticket(
    ticket_id: str,
    payload: AdminResolveTicketRequest,
    user: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    return admin_resolve_ticket(ticket_id, payload, user)
