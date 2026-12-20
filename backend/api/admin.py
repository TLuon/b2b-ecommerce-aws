"""Platform Admin Operations: KYB, Shop Management, 5% Settlements Payout & Chaos Panel."""

from __future__ import annotations

import time
import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from backend.api.flash_sales import invalidate_products_cache
from backend.common.authz import CurrentUser, Role, require_roles
from backend.common.config import FaultInjectMode
from backend.common.contracts import get_fault_injection, set_fault_injection
from backend.common.errors import (
    ForbiddenError,
    NotFoundError,
    OptimisticLockConflictError,
    ValidationError,
)
from backend.database.client import BaseDatabaseClient, get_db

router = APIRouter(prefix="/api/v1/admin", tags=["Platform Admin"])


class UpdateCompanyCreditRequest(BaseModel):
    kyb_status: Literal["VERIFIED", "PENDING_KYB", "REJECTED"] | None = Field(default=None, alias="kybStatus")
    credit_limit: int | None = Field(default=None, alias="creditLimit", ge=0)
    payment_terms: Literal["NET_30", "VIETQR"] | None = Field(default=None, alias="paymentTerms")

    model_config = {"populate_by_name": True}


class UpdateShopAdminRequest(BaseModel):
    status: Literal["ACTIVE", "SUSPENDED", "PENDING_REVIEW", "PENDING_APPROVAL", "REJECTED"] | None = None
    commission_rate: float | None = Field(default=None, alias="commissionRate", ge=0.0, le=0.30)

    model_config = {"populate_by_name": True}


class ReviewDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    reason: str | None = None


class SetFaultInjectionRequest(BaseModel):
    mode: FaultInjectMode


def _require_admin_service(user: CurrentUser) -> None:
    if user.role != Role.PLATFORM_ADMIN:
        raise ForbiddenError("Only PLATFORM_ADMIN can perform platform administration actions")


def _push_shop_notification(
    client: Any,
    shop_id: str,
    notif_type: str,
    title: str,
    message: str,
) -> None:
    now = int(time.time())
    notif_id = f"SN-{now}-{shop_id}"
    client.put_item(
        "Shop_Notifications",
        {
            "pk": f"SHOP#{shop_id}",
            "sk": f"NOTIF#{now}#{notif_id}",
            "notification_id": notif_id,
            "shop_id": shop_id,
            "type": notif_type,
            "title": title,
            "message": message,
            "is_read": False,
            "created_at": now,
        },
    )


def list_companies(user: CurrentUser, *, db: BaseDatabaseClient | None = None) -> list[dict[str, Any]]:
    _require_admin_service(user)
    client = db or get_db()
    companies = client.scan("B2B_Companies")
    companies.sort(key=lambda c: c.get("company_id", ""))
    return companies


def update_company_credit(
    company_id: str,
    payload: UpdateCompanyCreditRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Approve/update company KYB status and Net-30 credit limit (FR-03)."""
    _require_admin_service(user)
    client = db or get_db()
    company = client.get_item("B2B_Companies", f"COMP#{company_id}", "PROFILE")
    if company is None:
        raise NotFoundError(f"Company '{company_id}' not found", details={"companyId": company_id})

    updates: dict[str, Any] = {"updated_at": int(time.time()), "updated_by": user.user_id}
    if payload.kyb_status is not None:
        updates["kyb_status"] = payload.kyb_status
    if payload.credit_limit is not None:
        committed_credit = int(company.get("used_credit") or 0) + int(company.get("locked_credit") or 0)
        if int(payload.credit_limit) < committed_credit:
            raise ValidationError(
                f"Credit limit ({payload.credit_limit:,} VND) cannot be lower than committed credit ({committed_credit:,} VND)",
                details={"creditLimit": payload.credit_limit, "committedCredit": committed_credit},
            )
        updates["credit_limit"] = int(payload.credit_limit)
    if payload.payment_terms is not None:
        updates["payment_terms"] = payload.payment_terms

    current_version = int(company.get("version", 1))
    updated = client.update_item_with_version(
        "B2B_Companies",
        f"COMP#{company_id}",
        "PROFILE",
        updates,
        expected_version=current_version,
    )
    from backend.api.profile_notifications import push_buyer_notification

    push_buyer_notification(
        company_id,
        title="Hồ sơ KYB & Hạn mức tín dụng đã được cập nhật",
        message=(
            f"Admin Sàn đã cập nhật trạng thái KYB: {updated.get('kyb_status')} "
            f"| Hạn mức Net-30: {int(updated.get('credit_limit', 0)):,}đ."
        ),
        notif_type="KYB_UPDATE",
        ref_id=company_id,
        db=client,
    )
    return updated


def list_shops_admin(user: CurrentUser, *, db: BaseDatabaseClient | None = None) -> list[dict[str, Any]]:
    _require_admin_service(user)
    client = db or get_db()
    shops = client.scan("Shops")
    shops.sort(key=lambda s: s.get("shop_id", ""))
    return shops


def update_shop_admin(
    shop_id: str,
    payload: UpdateShopAdminRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Approve/suspend a shop and configure commission rate (FR-10, FR-11); invalidates catalog cache."""
    _require_admin_service(user)
    client = db or get_db()
    shop = client.get_item("Shops", f"SHOP#{shop_id}", "PROFILE")
    if shop is None:
        raise NotFoundError(f"Shop '{shop_id}' not found", details={"shopId": shop_id})

    if payload.status is not None:
        shop["status"] = payload.status
    if payload.commission_rate is not None:
        shop["commission_rate"] = float(payload.commission_rate)
    shop["updated_at"] = int(time.time())
    shop["updated_by"] = user.user_id

    client.put_item("Shops", shop)
    cleared_keys = invalidate_products_cache()
    return {
        "shop": shop,
        "cacheInvalidatedKeys": cleared_keys,
        "message": f"Đã cập nhật cửa hàng {shop_id} (status={shop['status']}, hoa hồng={shop['commission_rate'] * 100:.1f}%).",
    }


def list_settlements_admin(
    user: CurrentUser,
    *,
    shop_id: str | None = None,
    status: str | None = None,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """List shop settlements (5-6% platform commission & dispute deductions) with totals."""
    _require_admin_service(user)
    client = db or get_db()
    filters: dict[str, Any] = {}
    if shop_id:
        filters["shop_id"] = shop_id.strip()
    if status:
        filters["status"] = status.strip().upper()

    rows = client.scan("Shop_Settlements", filters=filters or None)
    rows.sort(key=lambda r: int(r.get("updated_at") or 0), reverse=True)

    return {
        "count": len(rows),
        "summary": {
            "totalGross": sum(int(r.get("gross_amount") or 0) for r in rows),
            "totalCommission": sum(int(r.get("commission_amount") or 0) for r in rows),
            "totalDisputeDeduction": sum(int(r.get("dispute_deduction") or 0) for r in rows),
            "totalNetPayout": sum(int(r.get("net_payout") or 0) for r in rows),
        },
        "settlements": rows,
    }


def payout_settlement(
    settlement_id: str,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Disburse READY shop settlement (FR-64) with Optimistic Locking preventing double payout."""
    _require_admin_service(user)
    client = db or get_db()
    matches = client.scan("Shop_Settlements", filters={"settlement_id": settlement_id})
    if not matches:
        raise NotFoundError(
            f"Settlement '{settlement_id}' not found",
            details={"settlementId": settlement_id},
        )

    rec = matches[0]
    if rec.get("status") != "READY":
        raise OptimisticLockConflictError(
            f"Settlement '{settlement_id}' cannot be paid out (current status={rec.get('status')})",
            details={"settlementId": settlement_id, "status": rec.get("status")},
        )

    now = int(time.time())
    payout_ref = f"PAYOUT-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    current_version = int(rec.get("version", 1))
    updated = client.update_item_with_version(
        "Shop_Settlements",
        rec["pk"],
        rec["sk"],
        {
            "status": "PAID_OUT",
            "payout_reference": payout_ref,
            "paid_out_by": user.user_id,
            "paid_out_at": now,
            "updated_at": now,
        },
        expected_version=current_version,
    )
    return {
        "settlement": updated,
        "payoutReference": payout_ref,
        "message": f"Đã giải ngân {int(updated['net_payout']):,}đ cho {updated['shop_id']} (Ref: {payout_ref}).",
    }


# ----------------------------------------------------------------------
# REST API Endpoints (All strictly PLATFORM_ADMIN)
# ----------------------------------------------------------------------
@router.get("/companies")
def api_admin_list_companies(
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    items = list_companies(admin)
    return {"count": len(items), "companies": items}


@router.patch("/companies/{company_id}/credit")
def api_admin_update_company_credit(
    company_id: str,
    payload: UpdateCompanyCreditRequest,
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    updated = update_company_credit(company_id, payload, admin)
    return {
        "company": updated,
        "message": f"Đã cập nhật KYB/hạn mức cho {company_id} (KYB={updated['kyb_status']}, Credit={updated['credit_limit']:,}đ).",
    }


@router.get("/shops")
def api_admin_list_shops(
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    items = list_shops_admin(admin)
    return {"count": len(items), "shops": items}


@router.patch("/shops/{shop_id}")
def api_admin_update_shop(
    shop_id: str,
    payload: UpdateShopAdminRequest,
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    return update_shop_admin(shop_id, payload, admin)


@router.patch("/shops/{shop_id}/review")
def api_admin_review_shop(
    shop_id: str,
    payload: ReviewDecisionRequest,
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    """Approve (ACTIVE) or reject (REJECTED) a newly registered shop."""
    _require_admin_service(admin)
    client = get_db()
    shop = client.get_item("Shops", f"SHOP#{shop_id}", "PROFILE")
    if shop is None:
        raise NotFoundError(f"Shop '{shop_id}' not found", details={"shopId": shop_id})
    new_status = "ACTIVE" if payload.decision == "APPROVE" else "REJECTED"
    updated = {
        **shop,
        "status": new_status,
        "reviewed_by": admin.user_id,
        "reviewed_at": int(time.time()),
        "rejection_reason": payload.reason if payload.decision == "REJECT" else None,
    }
    client.put_item("Shops", updated)
    invalidate_products_cache()
    _push_shop_notification(
        client,
        shop_id,
        "SHOP_REVIEW",
        "Hồ sơ Gian hàng đã được duyệt" if new_status == "ACTIVE" else "Hồ sơ Gian hàng bị từ chối",
        f"Gian hàng {shop_id} đã chuyển sang trạng thái {new_status}."
        + (f" Lý do: {payload.reason}" if payload.decision == "REJECT" and payload.reason else ""),
    )
    return {
        "shop": updated,
        "message": f"Đã {'duyệt' if new_status == 'ACTIVE' else 'từ chối'} gian hàng {shop_id}.",
    }


@router.get("/products")
def api_admin_list_products(
    approvalStatus: str | None = Query(default=None),
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    """List all products across all shops for Admin moderation queue."""
    _require_admin_service(admin)
    client = get_db()
    from backend.database.media_seed import enrich_product_media

    shops = {s["shop_id"]: s for s in client.scan("Shops")}
    prods = [enrich_product_media(p) for p in client.scan("Products_Catalog")]
    if approvalStatus:
        prods = [p for p in prods if p.get("approval_status", "APPROVED") == approvalStatus]
    prods.sort(key=lambda p: (0 if p.get("approval_status") == "PENDING_REVIEW" else 1, p.get("sku_code", "")))
    items = []
    for p in prods:
        sid = p.get("shop_id", "")
        shop = shops.get(sid, {})
        items.append(
            {
                **p,
                "skuCode": p.get("sku_code"),
                "shopId": sid,
                "shopName": shop.get("name") or shop.get("shop_name") or sid,
                "basePrice": p.get("base_price"),
                "approvalStatus": p.get("approval_status", "APPROVED"),
                "imageUrl": p.get("image_url"),
            }
        )
    return {"count": len(items), "products": items}


@router.patch("/products/{sku_code}/review")
def api_admin_review_product(
    sku_code: str,
    payload: ReviewDecisionRequest,
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    """Approve (APPROVED) or reject (REJECTED) a seller product submission."""
    _require_admin_service(admin)
    client = get_db()
    prod = client.get_item("Products_Catalog", f"PROD#{sku_code}", f"SKU#{sku_code}") or client.get_item(
        "Products_Catalog", f"PROD#{sku_code}", "META"
    )
    if prod is None:
        raise NotFoundError(f"Product '{sku_code}' not found", details={"skuCode": sku_code})
    new_status = "APPROVED" if payload.decision == "APPROVE" else "REJECTED"
    updated = {
        **prod,
        "approval_status": new_status,
        "reviewed_by": admin.user_id,
        "reviewed_at": int(time.time()),
        "rejection_reason": payload.reason if payload.decision == "REJECT" else None,
    }
    client.put_item("Products_Catalog", updated)
    invalidate_products_cache()
    shop_id = str(prod.get("shop_id") or "")
    if shop_id:
        _push_shop_notification(
            client,
            shop_id,
            "PRODUCT_REVIEW",
            f"Sản phẩm {sku_code} đã được duyệt" if new_status == "APPROVED" else f"Sản phẩm {sku_code} bị từ chối",
            f"Admin đã {'duyệt hiển thị' if new_status == 'APPROVED' else 'từ chối'} sản phẩm {sku_code}."
            + (f" Lý do: {payload.reason}" if payload.decision == "REJECT" and payload.reason else ""),
        )
    return {
        "product": updated,
        "message": f"Đã {'duyệt hiển thị' if new_status == 'APPROVED' else 'từ chối'} sản phẩm {sku_code}.",
    }


@router.get("/settlements")
def api_admin_list_settlements(
    shop_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    return list_settlements_admin(admin, shop_id=shop_id, status=status)


@router.post("/settlements/{settlement_id}/payout")
def api_admin_payout_settlement(
    settlement_id: str,
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    return payout_settlement(settlement_id, admin)


@router.get("/demo/fault-injection")
def api_admin_get_fault_injection(
    _admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    return {
        "mode": get_fault_injection(),
        "availableModes": ["NONE", "HOLD_FAIL", "PAYMENT_FAIL", "SHIPPING_FAIL"],
    }


@router.post("/demo/fault-injection")
def api_admin_set_fault_injection(
    payload: SetFaultInjectionRequest,
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    saved = set_fault_injection(payload.mode, updated_by=admin.user_id)
    return {
        "mode": saved["mode"],
        "updatedBy": saved["updated_by"],
        "updatedAt": saved["updated_at"],
        "message": f"Đã chuyển công tắc tiêm lỗi Chaos Engineering sang '{saved['mode']}'.",
    }
