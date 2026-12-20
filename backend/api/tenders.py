"""Reverse Auction B2B Tenders API (FR-50..52, TC-13, Contract C4 Tender->Order)."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, Role, require_roles, require_verified_kyb
from backend.common.contracts import (
    TenderAwardOrderRequest,
    create_order_from_tender_contract,
)
from backend.common.errors import (
    ForbiddenError,
    NotFoundError,
    OptimisticLockConflictError,
    ShopNotActiveError,
    ValidationError,
)
from backend.database.client import BaseDatabaseClient, get_db

router = APIRouter(prefix="/api/v1", tags=["B2B Tenders"])


class CreateTenderRequest(BaseModel):
    title: str = Field(min_length=5, max_length=300)
    category: str = Field(min_length=2, max_length=64)
    target_qty: int = Field(alias="targetQty", gt=0)
    max_budget: int = Field(alias="maxBudget", gt=0)
    delivery_deadline: str = Field(alias="deliveryDeadline", min_length=10, max_length=10)
    requirements: str = Field(default="", max_length=2000)

    model_config = {"populate_by_name": True}


class SubmitBidRequest(BaseModel):
    bid_unit_price: int = Field(alias="bidUnitPrice", gt=0)
    total_bid_amount: int = Field(alias="totalBidAmount", gt=0)
    warranty_months: int = Field(default=12, alias="warrantyMonths", ge=0)
    delivery_days: int = Field(alias="deliveryDays", gt=0)
    note: str = Field(default="", max_length=1000)

    model_config = {"populate_by_name": True}


class AwardTenderRequest(BaseModel):
    shop_id: str = Field(alias="shopId", min_length=1)

    model_config = {"populate_by_name": True}


def _parse_deadline_epoch(date_str: str) -> int:
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d").replace(
            hour=23, minute=59, second=59, tzinfo=timezone.utc
        )
    except ValueError as exc:
        raise ValidationError(
            "deliveryDeadline must use YYYY-MM-DD format",
            details={"deliveryDeadline": date_str},
        ) from exc
    return int(dt.timestamp())


def create_tender(
    payload: CreateTenderRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Open a new B2B reverse-auction tender (verified buyer companies only)."""
    if user.role not in (Role.REQUESTER, Role.APPROVER, Role.COMP_ADMIN):
        raise ForbiddenError("Only buyer company members can open B2B tenders")
    require_verified_kyb(user)

    client = db or get_db()
    now = int(time.time())
    deadline_epoch = _parse_deadline_epoch(payload.delivery_deadline)
    if deadline_epoch <= now:
        raise ValidationError("deliveryDeadline must be in the future")

    tender_id = f"TND-{time.strftime('%Y')}-{uuid.uuid4().hex[:6].upper()}"
    item: dict[str, Any] = {
        "pk": f"TENDER#{tender_id}",
        "sk": "META",
        "tender_id": tender_id,
        "creator_company_id": user.company_id,
        "creator_company_name": user.company_name or user.company_id,
        "title": payload.title.strip(),
        "category": payload.category.strip().upper(),
        "target_qty": int(payload.target_qty),
        "max_budget": int(payload.max_budget),
        "delivery_deadline": payload.delivery_deadline,
        "deadline": deadline_epoch,
        "requirements": payload.requirements.strip(),
        "bids_count": 0,
        "status": "OPEN_BIDDING",
        "awarded_shop_id": None,
        "awarded_order_id": None,
        "version": 1,
        "created_by": user.user_id,
        "created_at": now,
    }
    client.put_item("B2B_Tenders", item, if_not_exists=True)
    return item


def list_tenders(
    *,
    status: str | None = None,
    company_id: str | None = None,
    db: BaseDatabaseClient | None = None,
) -> list[dict[str, Any]]:
    """Return B2B tenders sorted newest-first with optional status/company filtering."""
    client = db or get_db()
    filters: dict[str, Any] = {}
    if status:
        filters["status"] = status.strip().upper()
    if company_id:
        filters["creator_company_id"] = company_id.strip()
    tenders = client.scan("B2B_Tenders", filters=filters or None)
    tenders.sort(key=lambda t: int(t.get("created_at") or 0), reverse=True)
    return tenders


def get_tender_detail(
    tender_id: str,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Return tender metadata plus all competitive shop bids sorted lowest price first."""
    client = db or get_db()
    tender = client.get_item("B2B_Tenders", f"TENDER#{tender_id}", "META")
    if tender is None:
        raise NotFoundError(f"Tender '{tender_id}' not found", details={"tenderId": tender_id})

    bids = client.query("Tender_Bids", f"TENDER#{tender_id}", sk_prefix="BID#")
    bids.sort(key=lambda b: (int(b.get("total_bid_amount") or 0), int(b.get("delivery_days") or 999)))
    return {
        "tender": tender,
        "bids": bids,
    }


def submit_tender_bid(
    tender_id: str,
    payload: SubmitBidRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Allow an ACTIVE shop owner to submit or update a competitive bid on an open tender."""
    if user.role != Role.SHOP_OWNER or not user.shop_id:
        raise ForbiddenError("Only an active SHOP_OWNER can submit bids")

    client = db or get_db()
    shop_id = user.shop_id
    shop = client.get_item("Shops", f"SHOP#{shop_id}", "PROFILE")
    if not shop or shop.get("status") != "ACTIVE":
        raise ShopNotActiveError(
            f"Shop '{shop_id}' is suspended or not active",
            details={"shopId": shop_id},
        )

    tender = client.get_item("B2B_Tenders", f"TENDER#{tender_id}", "META")
    if tender is None:
        raise NotFoundError(f"Tender '{tender_id}' not found", details={"tenderId": tender_id})
    if tender.get("status") != "OPEN_BIDDING":
        raise ValidationError(
            f"Tender '{tender_id}' is not open for bidding (status={tender.get('status')})",
            details={"tenderId": tender_id, "status": tender.get("status")},
        )

    now = int(time.time())
    if int(tender.get("deadline") or 0) <= now:
        raise ValidationError(f"Tender '{tender_id}' bidding deadline has passed")

    max_budget = int(tender["max_budget"])
    if int(payload.total_bid_amount) > max_budget:
        raise ValidationError(
            f"Total bid amount ({payload.total_bid_amount:,} VND) exceeds max budget ({max_budget:,} VND)",
            details={"totalBidAmount": payload.total_bid_amount, "maxBudget": max_budget},
        )

    bid_item: dict[str, Any] = {
        "pk": f"TENDER#{tender_id}",
        "sk": f"BID#{shop_id}",
        "bid_id": f"BID-{shop_id}",
        "tender_id": tender_id,
        "shop_id": shop_id,
        "shop_name": shop.get("shop_name", shop_id),
        "bid_unit_price": int(payload.bid_unit_price),
        "total_bid_amount": int(payload.total_bid_amount),
        "warranty_months": int(payload.warranty_months),
        "delivery_days": int(payload.delivery_days),
        "note": payload.note.strip(),
        "status": "SUBMITTED",
        "submitted_by": user.user_id,
        "created_at": now,
    }
    client.put_item("Tender_Bids", bid_item)

    all_bids = client.query("Tender_Bids", f"TENDER#{tender_id}", sk_prefix="BID#")
    tender["bids_count"] = len(all_bids)
    client.put_item("B2B_Tenders", tender)

    from backend.api.profile_notifications import push_buyer_notification

    push_buyer_notification(
        str(tender.get("creator_company_id") or ""),
        title=f"Gói thầu {tender_id} có báo giá mới",
        message=(
            f"{bid_item['shop_name']} vừa gửi báo giá {bid_item['total_bid_amount']:,}đ "
            f"(giao trong {bid_item['delivery_days']} ngày)."
        ),
        notif_type="RFQ_BID",
        ref_id=tender_id,
        db=client,
    )
    return bid_item


def award_tender(
    tender_id: str,
    payload: AwardTenderRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Award an open tender to a winning shop and trigger Contract C4 order creation."""
    if user.role not in (Role.REQUESTER, Role.APPROVER, Role.COMP_ADMIN):
        raise ForbiddenError("Only buyer company members can award B2B tenders")
    require_verified_kyb(user)

    client = db or get_db()
    tender = client.get_item("B2B_Tenders", f"TENDER#{tender_id}", "META")
    if tender is None:
        raise NotFoundError(f"Tender '{tender_id}' not found", details={"tenderId": tender_id})

    if tender.get("creator_company_id") != user.company_id:
        raise ForbiddenError(
            "Only the company that opened this tender can award it",
            details={"tenderCreator": tender.get("creator_company_id"), "callerCompany": user.company_id},
        )

    if tender.get("status") != "OPEN_BIDDING":
        raise OptimisticLockConflictError(
            f"Tender '{tender_id}' has already been finalized (status={tender.get('status')})",
            details={"tenderId": tender_id, "status": tender.get("status")},
        )

    winning_shop_id = payload.shop_id.strip()
    winning_shop = client.get_item("Shops", f"SHOP#{winning_shop_id}", "PROFILE")
    if not winning_shop or winning_shop.get("status") != "ACTIVE":
        raise ShopNotActiveError(
            f"Shop '{winning_shop_id}' is suspended or not active and cannot be awarded",
            details={"shopId": winning_shop_id},
        )

    winning_bid = client.get_item("Tender_Bids", f"TENDER#{tender_id}", f"BID#{winning_shop_id}")
    if winning_bid is None:
        raise NotFoundError(
            f"No bid found from shop '{winning_shop_id}' for tender '{tender_id}'",
            details={"tenderId": tender_id, "shopId": winning_shop_id},
        )

    # Atomically claim tender award transition via Optimistic Locking before creating order
    current_version = int(tender.get("version", 1))
    now = int(time.time())
    locked_tender = client.update_item_with_version(
        "B2B_Tenders",
        f"TENDER#{tender_id}",
        "META",
        {
            "status": "AWARDED",
            "awarded_shop_id": winning_shop_id,
            "awarded_at": now,
        },
        expected_version=current_version,
    )

    # Mark winning bid AWARDED and other bids NOT_SELECTED
    all_bids = client.query("Tender_Bids", f"TENDER#{tender_id}", sk_prefix="BID#")
    for b in all_bids:
        b["status"] = "AWARDED" if b.get("shop_id") == winning_shop_id else "NOT_SELECTED"
        client.put_item("Tender_Bids", b)

    # Trigger Contract C4: create official B2B order locking the winning bid price
    order_res = create_order_from_tender_contract(
        TenderAwardOrderRequest(
            tender_id=tender_id,
            company_id=user.company_id,
            shop_id=winning_shop_id,
            title=tender["title"],
            target_qty=int(tender["target_qty"]),
            bid_unit_price=int(winning_bid["bid_unit_price"]),
            total_bid_amount=int(winning_bid["total_bid_amount"]),
            warranty_months=int(winning_bid.get("warranty_months", 12)),
            delivery_days=int(winning_bid.get("delivery_days", 14)),
        )
    )

    client.update_item_with_version(
        "B2B_Tenders",
        f"TENDER#{tender_id}",
        "META",
        {"awarded_order_id": order_res.order_id},
        expected_version=int(locked_tender["version"]),
    )

    return {
        "tenderId": tender_id,
        "status": "AWARDED",
        "awardedShopId": winning_shop_id,
        "orderId": order_res.order_id,
        "totalAmount": order_res.total_amount,
        "message": f"Đã trao thầu thành công cho {winning_shop_id} và tự động tạo đơn hàng {order_res.order_id}.",
    }


# ----------------------------------------------------------------------
# REST API Endpoints
# ----------------------------------------------------------------------
@router.post("/tenders", status_code=201)
def api_create_tender(
    payload: CreateTenderRequest,
    user: CurrentUser = Depends(require_roles(Role.REQUESTER, Role.APPROVER, Role.COMP_ADMIN)),
) -> dict[str, Any]:
    created = create_tender(payload, user)
    return {
        "tenderId": created["tender_id"],
        "status": created["status"],
        "message": "Gói thầu đã được mở công khai cho các nhà cung cấp trên sàn nộp giá chào.",
        "tender": created,
    }


@router.get("/tenders")
def api_list_tenders(
    status: str | None = Query(default=None),
    company_id: str | None = Query(default=None),
) -> dict[str, Any]:
    items = list_tenders(status=status, company_id=company_id)
    return {"count": len(items), "tenders": items}


@router.get("/tenders/{tender_id}")
def api_get_tender(tender_id: str) -> dict[str, Any]:
    return get_tender_detail(tender_id)


@router.post("/tenders/{tender_id}/bid")
def api_submit_bid(
    tender_id: str,
    payload: SubmitBidRequest,
    user: CurrentUser = Depends(require_roles(Role.SHOP_OWNER)),
) -> dict[str, Any]:
    bid = submit_tender_bid(tender_id, payload, user)
    return {
        "bidId": bid["bid_id"],
        "status": bid["status"],
        "message": "Hồ sơ chào thầu đã được gửi thành công.",
        "bid": bid,
    }


@router.post("/tenders/{tender_id}/award")
def api_award_tender(
    tender_id: str,
    payload: AwardTenderRequest,
    user: CurrentUser = Depends(require_roles(Role.REQUESTER, Role.APPROVER, Role.COMP_ADMIN)),
) -> dict[str, Any]:
    return award_tender(tender_id, payload, user)
