"""Multi-tier Vouchers API (Platform + Shop) and Contract C1 implementation (FR-30, TC-12)."""

from __future__ import annotations

import time
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, Role, require_roles
from backend.common.contracts import (
    VoucherApplyRequest,
    VoucherApplyResult,
    VoucherDiscountItem,
)
from backend.common.errors import (
    ForbiddenError,
    ShopNotActiveError,
    ValidationError,
    VoucherInvalidError,
)
from backend.database.client import BaseDatabaseClient, get_db

router = APIRouter(prefix="/api/v1", tags=["Vouchers"])


class CreateShopVoucherRequest(BaseModel):
    code: str = Field(min_length=3, max_length=32)
    discount_type: Literal["PERCENT", "FIXED_AMOUNT"] = Field(alias="discountType")
    discount_value: int = Field(alias="discountValue", gt=0)
    min_order_value: int = Field(default=0, alias="minOrderValue", ge=0)
    max_discount_cap: int | None = Field(default=None, alias="maxDiscountCap", gt=0)
    usage_limit: int = Field(default=100, alias="usageLimit", gt=0)
    valid_days: int = Field(default=30, alias="validDays", gt=0, le=365)
    description: str = ""

    model_config = {"populate_by_name": True}


def _is_voucher_usable(voucher: dict[str, Any], now: int) -> bool:
    if voucher.get("status") != "ACTIVE":
        return False
    valid_until = int(voucher.get("valid_until") or 0)
    if valid_until <= now:
        return False
    usage_limit = int(voucher.get("usage_limit") or 0)
    used_count = int(voucher.get("used_count") or 0)
    return used_count < usage_limit


def _compute_discount(voucher: dict[str, Any], eligible_amount: int) -> int:
    discount_type = voucher["discount_type"]
    discount_value = int(voucher["discount_value"])
    if discount_type == "FIXED_AMOUNT":
        return min(discount_value, eligible_amount)
    if discount_type == "PERCENT":
        raw_discount = (eligible_amount * discount_value) // 100
        cap = voucher.get("max_discount_cap")
        if cap is not None:
            raw_discount = min(raw_discount, int(cap))
        return min(raw_discount, eligible_amount)
    raise VoucherInvalidError(f"Unsupported voucher discount_type '{discount_type}'")


def list_available_vouchers(
    *,
    shop_id: str | None = None,
    db: BaseDatabaseClient | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Return active, unexpired, available Platform and Shop vouchers."""
    client = db or get_db()
    now = int(time.time())

    platform_all = client.scan("Platform_Vouchers")
    platform_active = [v for v in platform_all if _is_voucher_usable(v, now)]

    active_shop_ids = {
        s["shop_id"]
        for s in client.scan("Shops")
        if s.get("status") == "ACTIVE" and s.get("shop_id")
    }

    if shop_id:
        shop_all = client.query("Shop_Vouchers", f"SHOP#{shop_id}", sk_prefix="VOUCHER#")
    else:
        shop_all = client.scan("Shop_Vouchers")
    shop_active = [
        v
        for v in shop_all
        if _is_voucher_usable(v, now) and v.get("shop_id") in active_shop_ids
    ]

    return {
        "platformVouchers": platform_active,
        "shopVouchers": shop_active,
    }


def create_shop_voucher(
    shop_id: str,
    payload: CreateShopVoucherRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Allow SHOP_OWNER (for their own shop) or PLATFORM_ADMIN to issue a shop voucher."""
    if user.role not in (Role.SHOP_OWNER, Role.PLATFORM_ADMIN):
        raise ForbiddenError(
            f"Role '{user.role.value}' is not permitted to create shop vouchers",
            details={"requiredRoles": [Role.SHOP_OWNER.value, Role.PLATFORM_ADMIN.value]},
        )
    if user.role == Role.SHOP_OWNER and user.shop_id != shop_id:
        raise ForbiddenError(
            f"Shop owner '{user.shop_id}' cannot create vouchers for '{shop_id}'",
            details={"ownerShopId": user.shop_id, "targetShopId": shop_id},
        )

    client = db or get_db()
    shop = client.get_item("Shops", f"SHOP#{shop_id}", "PROFILE")
    if not shop or shop.get("status") != "ACTIVE":
        raise ShopNotActiveError(
            f"Shop '{shop_id}' is not active or does not exist",
            details={"shopId": shop_id},
        )

    code = payload.code.strip().upper()
    if len(code) < 3 or " " in code:
        raise ValidationError("Voucher code must be at least 3 characters without spaces")

    if payload.discount_type == "PERCENT" and payload.discount_value > 100:
        raise ValidationError("PERCENT voucher discount_value must be between 1 and 100")

    max_cap = payload.max_discount_cap
    if payload.discount_type == "FIXED_AMOUNT":
        max_cap = payload.discount_value
    elif max_cap is None:
        raise ValidationError("PERCENT voucher requires max_discount_cap > 0")

    now = int(time.time())
    item: dict[str, Any] = {
        "pk": f"SHOP#{shop_id}",
        "sk": f"VOUCHER#{code}",
        "shop_id": shop_id,
        "code": code,
        "scope": "SHOP",
        "discount_type": payload.discount_type,
        "discount_value": int(payload.discount_value),
        "min_order_value": int(payload.min_order_value),
        "max_discount_cap": int(max_cap),
        "usage_limit": int(payload.usage_limit),
        "used_count": 0,
        "status": "ACTIVE",
        "valid_until": now + payload.valid_days * 86400,
        "description": payload.description or f"Voucher shop {shop_id} ({code})",
        "created_by": user.user_id,
        "created_at": now,
    }
    return client.put_item("Shop_Vouchers", item, if_not_exists=True)


def apply_vouchers(
    request: VoucherApplyRequest,
    *,
    db: BaseDatabaseClient | None = None,
) -> VoucherApplyResult:
    """Contract C1: sequentially apply Shop vouchers then Platform voucher using integer VND."""
    client = db or get_db()
    now = int(time.time())

    shop_subtotals: dict[str, int] = {}
    for item in request.items:
        shop_subtotals[item.shop_id] = shop_subtotals.get(item.shop_id, 0) + int(item.line_subtotal)

    subtotal_before = sum(shop_subtotals.values())
    applied: list[VoucherDiscountItem] = []

    # Step 1: Apply shop vouchers per shop
    shop_discount_total = 0
    for shop_id, raw_code in request.shop_voucher_codes.items():
        code = raw_code.strip().upper()
        if not code:
            continue
        if shop_id not in shop_subtotals:
            raise VoucherInvalidError(
                f"Shop voucher '{code}' does not match any items from shop '{shop_id}' in cart",
                details={"shopId": shop_id, "code": code},
            )
        shop = client.get_item("Shops", f"SHOP#{shop_id}", "PROFILE")
        if not shop or shop.get("status") != "ACTIVE":
            raise ShopNotActiveError(
                f"Shop '{shop_id}' is suspended or not active; voucher '{code}' cannot be applied",
                details={"shopId": shop_id, "code": code},
            )
        voucher = client.get_item("Shop_Vouchers", f"SHOP#{shop_id}", f"VOUCHER#{code}")
        if voucher is None:
            raise VoucherInvalidError(
                f"Shop voucher '{code}' not found for shop '{shop_id}'",
                details={"shopId": shop_id, "code": code},
            )
        if not _is_voucher_usable(voucher, now):
            raise VoucherInvalidError(
                f"Shop voucher '{code}' is inactive, expired, or reached usage limit",
                details={"shopId": shop_id, "code": code},
            )
        shop_subtotal = shop_subtotals[shop_id]
        min_order = int(voucher.get("min_order_value") or 0)
        if shop_subtotal < min_order:
            raise VoucherInvalidError(
                f"Shop voucher '{code}' requires minimum shop subtotal of {min_order:,} VND",
                details={"shopId": shop_id, "code": code, "minOrderValue": min_order, "actual": shop_subtotal},
            )
        discount = _compute_discount(voucher, shop_subtotal)
        shop_discount_total += discount
        applied.append(
            VoucherDiscountItem(
                scope="SHOP",
                code=code,
                shop_id=shop_id,
                discount_amount=discount,
            )
        )

    # Step 2: Apply platform voucher on remaining subtotal after shop vouchers
    remaining_after_shop = subtotal_before - shop_discount_total
    platform_discount_total = 0
    if request.platform_voucher_code:
        p_code = request.platform_voucher_code.strip().upper()
        if p_code:
            p_voucher = client.get_item("Platform_Vouchers", f"VOUCHER#{p_code}", "RULE")
            if p_voucher is None:
                raise VoucherInvalidError(
                    f"Platform voucher '{p_code}' not found",
                    details={"code": p_code},
                )
            if not _is_voucher_usable(p_voucher, now):
                raise VoucherInvalidError(
                    f"Platform voucher '{p_code}' is inactive, expired, or reached usage limit",
                    details={"code": p_code},
                )
            min_order = int(p_voucher.get("min_order_value") or 0)
            if remaining_after_shop < min_order:
                raise VoucherInvalidError(
                    f"Platform voucher '{p_code}' requires minimum order value of {min_order:,} VND",
                    details={"code": p_code, "minOrderValue": min_order, "actual": remaining_after_shop},
                )
            platform_discount_total = _compute_discount(p_voucher, remaining_after_shop)
            applied.append(
                VoucherDiscountItem(
                    scope="PLATFORM",
                    code=p_code,
                    shop_id=None,
                    discount_amount=platform_discount_total,
                )
            )

    total_discount = shop_discount_total + platform_discount_total
    final_payable = max(0, subtotal_before - total_discount)

    return VoucherApplyResult(
        subtotal_before_vouchers=subtotal_before,
        shop_discount_total=shop_discount_total,
        platform_discount_total=platform_discount_total,
        total_discount=total_discount,
        final_payable_amount=final_payable,
        applied_vouchers=applied,
    )


def increment_voucher_usage(
    platform_code: str | None = None,
    shop_codes: dict[str, str] | None = None,
    *,
    db: BaseDatabaseClient | None = None,
) -> None:
    """Increment used_count for redeemed vouchers upon order confirmation."""
    client = db or get_db()
    if platform_code:
        code = platform_code.strip().upper()
        rec = client.get_item("Platform_Vouchers", f"VOUCHER#{code}", "RULE")
        if rec and int(rec.get("used_count") or 0) < int(rec.get("usage_limit") or 0):
            rec["used_count"] = int(rec.get("used_count") or 0) + 1
            client.put_item("Platform_Vouchers", rec)
    for shop_id, raw_code in (shop_codes or {}).items():
        code = raw_code.strip().upper()
        rec = client.get_item("Shop_Vouchers", f"SHOP#{shop_id}", f"VOUCHER#{code}")
        if rec and int(rec.get("used_count") or 0) < int(rec.get("usage_limit") or 0):
            rec["used_count"] = int(rec.get("used_count") or 0) + 1
            client.put_item("Shop_Vouchers", rec)


# ----------------------------------------------------------------------
# REST API Endpoints
# ----------------------------------------------------------------------
@router.get("/vouchers")
def api_list_vouchers(shop_id: str | None = Query(default=None)) -> dict[str, Any]:
    return list_available_vouchers(shop_id=shop_id)


@router.post("/shops/{shop_id}/vouchers", status_code=201)
def api_create_shop_voucher(
    shop_id: str,
    payload: CreateShopVoucherRequest,
    user: CurrentUser = Depends(require_roles(Role.SHOP_OWNER, Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    created = create_shop_voucher(shop_id=shop_id, payload=payload, user=user)
    return {
        "voucher": created,
        "message": f"Đã phát hành mã giảm giá '{created['code']}' cho {shop_id}.",
    }


@router.post("/vouchers/preview", response_model=VoucherApplyResult)
def api_preview_vouchers(payload: VoucherApplyRequest) -> VoucherApplyResult:
    return apply_vouchers(payload)
