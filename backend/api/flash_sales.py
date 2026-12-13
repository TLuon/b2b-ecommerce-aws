"""Flash Sale High-Concurrency API (Redis/Memory < 2ms) & Catalog Cache Helper (FR-31, FR-32, TC-17)."""

from __future__ import annotations

import time
from typing import Any, Callable

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, Role, require_roles, require_verified_kyb
from backend.common.errors import FlashSaleSoldOutError, NotFoundError, ValidationError
from backend.database.client import BaseDatabaseClient, get_db
from backend.database.redis_client import CacheClient, get_cache

router = APIRouter(prefix="/api/v1", tags=["Flash Sales"])

CATALOG_CACHE_PREFIX = "catalog:products:"


class ClaimFlashSalePayload(BaseModel):
    sku_code: str = Field(alias="skuCode", min_length=1)
    qty: int = Field(default=1, gt=0)

    model_config = {"populate_by_name": True}


def _find_campaign(
    campaign_id: str,
    sku_code: str,
    *,
    db: BaseDatabaseClient,
    cache: CacheClient,
) -> dict[str, Any]:
    meta_key = f"flash_meta:{campaign_id}:{sku_code}"
    cached = cache.get_json(meta_key)
    if cached is not None:
        return cached

    rows = db.query("Flash_Sale_Campaigns", f"FLASH#{campaign_id}", sk_prefix="SKU#")
    for row in rows:
        if row.get("sku_code") == sku_code:
            cache.set_json(meta_key, row, ttl_seconds=60)
            return row
    raise NotFoundError(
        f"Flash Sale campaign '{campaign_id}' with SKU '{sku_code}' not found",
        details={"campaignId": campaign_id, "skuCode": sku_code},
    )


def list_active_flash_sales(
    *,
    db: BaseDatabaseClient | None = None,
    cache: CacheClient | None = None,
) -> dict[str, Any]:
    """Return active Flash Sale campaigns with live countdown and Redis/Memory remaining quota."""
    client = db or get_db()
    cache_client = cache or get_cache()
    now = int(time.time())

    campaigns = client.scan("Flash_Sale_Campaigns", filters={"status": "ACTIVE"})
    active_list: list[dict[str, Any]] = []
    for c in campaigns:
        starts_at = int(c.get("starts_at") or 0)
        ends_at = int(c.get("ends_at") or 0)
        if starts_at > now or ends_at <= now:
            continue
        quota_key = c["redis_quota_key"]
        live_remaining = cache_client.get_quota(quota_key)
        if live_remaining is None:
            live_remaining = int(c.get("remaining_qty", 0))
            cache_client.set_quota(quota_key, live_remaining, ttl_seconds=max(60, ends_at - now))

        total_quota = int(c["total_quota"])
        orig_price = int(c["original_price"])
        flash_price = int(c["flash_price"])
        discount_pct = int(round(((orig_price - flash_price) / orig_price) * 100)) if orig_price > 0 else 0

        active_list.append(
            {
                "campaignId": c["campaign_id"],
                "title": c["title"],
                "shopId": c["shop_id"],
                "skuCode": c["sku_code"],
                "productName": c["product_name"],
                "originalPrice": orig_price,
                "flashPrice": flash_price,
                "discountPct": discount_pct,
                "totalQuota": total_quota,
                "remainingQty": live_remaining,
                "soldQty": max(0, total_quota - live_remaining),
                "startsAt": int(c.get("starts_at") or 0),
                "endsAt": ends_at,
                "countdownSeconds": max(0, ends_at - now),
                "status": "SOLD_OUT" if live_remaining <= 0 else "ACTIVE",
            }
        )

    return {
        "cacheMode": cache_client.backend_mode,
        "serverTime": now,
        "campaigns": active_list,
    }


def claim_flash_sale_quota(
    campaign_id: str,
    sku_code: str,
    qty: int,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
    cache: CacheClient | None = None,
) -> dict[str, Any]:
    """Atomically claim Flash Sale quota in Redis/Memory (< 2ms), rejecting sold-out at RAM."""
    require_verified_kyb(user)
    client = db or get_db()
    cache_client = cache or get_cache()
    now = int(time.time())

    campaign = _find_campaign(campaign_id, sku_code, db=client, cache=cache_client)
    starts_at = int(campaign.get("starts_at") or 0)
    ends_at = int(campaign.get("ends_at") or 0)
    if campaign.get("status") != "ACTIVE" or starts_at > now or ends_at <= now:
        raise ValidationError(
            f"Flash Sale campaign '{campaign_id}' is not currently active",
            details={"campaignId": campaign_id, "startsAt": starts_at, "endsAt": ends_at},
        )

    quota_key = campaign["redis_quota_key"]
    if cache_client.get_quota(quota_key) is None:
        cache_client.set_quota(quota_key, int(campaign.get("remaining_qty", 0)), ttl_seconds=86400)

    ok, remaining, latency_ms = cache_client.atomic_claim_quota(quota_key, qty)
    if not ok:
        raise FlashSaleSoldOutError(
            f"Suất Flash Sale cho '{sku_code}' đã hết (từ chối ngay tại tầng cache RAM)",
            details={
                "campaignId": campaign_id,
                "skuCode": sku_code,
                "remainingQty": max(0, remaining),
                "latencyMs": latency_ms,
                "cacheMode": cache_client.backend_mode,
            },
        )

    # Sync latest remaining_qty from RAM/Redis to DB so burst writes always converge accurately
    latest_remaining = cache_client.get_quota(quota_key)
    converged_remaining = remaining if latest_remaining is None else min(remaining, latest_remaining)
    updated_campaign = dict(campaign)
    updated_campaign["remaining_qty"] = converged_remaining
    client.put_item("Flash_Sale_Campaigns", updated_campaign)

    flash_price = int(campaign["flash_price"])
    return {
        "claimed": True,
        "campaignId": campaign_id,
        "shopId": campaign["shop_id"],
        "skuCode": sku_code,
        "companyId": user.company_id,
        "qty": qty,
        "flashPrice": flash_price,
        "totalAmount": flash_price * qty,
        "remainingQty": remaining,
        "cacheMode": cache_client.backend_mode,
        "latencyMs": latency_ms,
    }


# ----------------------------------------------------------------------
# Contract C4: Catalog Cache Helpers for Person A's GET /products
# ----------------------------------------------------------------------
def get_or_set_products_cache(
    cache_key: str,
    loader_fn: Callable[[], Any],
    *,
    ttl_seconds: int = 120,
    cache: CacheClient | None = None,
) -> tuple[Any, bool, float]:
    """Read-through cache for GET /products (< 2ms hit). Returns (data, cache_hit, latency_ms)."""
    cache_client = cache or get_cache()
    full_key = cache_key if cache_key.startswith(CATALOG_CACHE_PREFIX) else f"{CATALOG_CACHE_PREFIX}{cache_key}"

    start = time.perf_counter()
    cached = cache_client.get_json(full_key)
    if cached is not None:
        elapsed = round((time.perf_counter() - start) * 1000.0, 3)
        return cached, True, elapsed

    data = loader_fn()
    cache_client.set_json(full_key, data, ttl_seconds=ttl_seconds)
    elapsed = round((time.perf_counter() - start) * 1000.0, 3)
    return data, False, elapsed


def invalidate_products_cache(*, cache: CacheClient | None = None) -> int:
    """Invalidate all cached product catalog entries after price/stock updates."""
    cache_client = cache or get_cache()
    return cache_client.delete_prefix(CATALOG_CACHE_PREFIX)


# ----------------------------------------------------------------------
# REST API Endpoints
# ----------------------------------------------------------------------
@router.get("/flash-sales/active")
def api_list_active_flash_sales() -> dict[str, Any]:
    return list_active_flash_sales()


@router.post("/flash-sales/{campaign_id}/claim")
def api_claim_flash_sale(
    campaign_id: str,
    payload: ClaimFlashSalePayload,
    user: CurrentUser = Depends(require_roles(Role.REQUESTER, Role.APPROVER, Role.COMP_ADMIN)),
) -> dict[str, Any]:
    return claim_flash_sale_quota(
        campaign_id=campaign_id,
        sku_code=payload.sku_code,
        qty=payload.qty,
        user=user,
    )
