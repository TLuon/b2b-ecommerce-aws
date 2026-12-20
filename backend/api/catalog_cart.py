"""
API Group 1: Products Catalog, Shops Storefront, Users (for Role Switcher), and Multi-Shop Cart Pricing.
Endpoints:
- GET  /api/v1/shops
- GET  /api/v1/shops/{shop_id}
- GET  /api/v1/products
- GET  /api/v1/products/{sku_code}
- POST /api/v1/carts/price
- GET  /api/v1/users
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.common.db import get_db
from backend.common.pricing import PricingError, calculate_cart_pricing, resolve_unit_price
from backend.database.media_seed import enrich_product_media, enrich_shop_media

router = APIRouter(prefix="/api/v1", tags=["Catalog & Cart"])


class CartItemInput(BaseModel):
    skuCode: str
    qty: int = Field(..., gt=0)
    warehouseId: Optional[str] = None


class CartPriceRequest(BaseModel):
    companyId: Optional[str] = None
    items: List[CartItemInput]
    voucherCodes: Optional[List[str]] = None


@router.get("/users")
def list_users(companyId: Optional[str] = Query(default=None)):
    """Return real users & companies from DynamoDB tables (powers Role Switcher)."""
    db = get_db()
    if companyId:
        users = db.query("B2B_Users", pk=f"COMP#{companyId}", sk_prefix="USER#")
    else:
        users = db.scan("B2B_Users")
    companies = {c["company_id"]: c for c in db.scan("B2B_Companies")}
    enriched = []
    for u in users:
        comp = companies.get(u["company_id"], {})
        enriched.append(
            {
                "userId": u["user_id"],
                "companyId": u["company_id"],
                "companyName": comp.get("name", ""),
                "kybStatus": comp.get("kyb_status", ""),
                "creditLimit": comp.get("credit_limit", 0),
                "availableCredit": max(
                    0,
                    int(comp.get("credit_limit", 0))
                    - int(comp.get("locked_credit", 0))
                    - int(comp.get("used_credit", 0)),
                ),
                "fullName": u["full_name"],
                "role": u["role"],
                "autoApproveLimit": u.get("auto_approve_limit"),
                "shopId": u.get("shop_id"),
            }
        )
    return {"users": enriched, "count": len(enriched)}


@router.get("/shops")
def list_shops(
    includeSuspended: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=12, ge=1, le=100),
):
    """List shops from `Shops` table with media & pagination. By default hides SUSPENDED shops (FR-11)."""
    db = get_db()
    shops = db.scan("Shops")
    if not includeSuspended:
        shops = [s for s in shops if s.get("status") == "ACTIVE"]

    if search and search.strip():
        q = search.strip().lower()
        shops = [
            s
            for s in shops
            if q in (s.get("name") or s.get("shop_name") or "").lower()
            or q in s.get("shop_id", "").lower()
            or q in (s.get("category") or "").lower()
        ]

    prods = db.scan("Products_Catalog")
    prod_counts: Dict[str, int] = {}
    for p in prods:
        if p.get("approval_status", "APPROVED") == "APPROVED" and p.get("status", "ACTIVE") == "ACTIVE":
            sid = p.get("shop_id", "")
            prod_counts[sid] = prod_counts.get(sid, 0) + 1

    enriched_shops = []
    for s in sorted(shops, key=lambda item: item["shop_id"]):
        es = enrich_shop_media(s)
        sid = es["shop_id"]
        enriched_shops.append(
            {
                **es,
                "shopId": sid,
                "name": es.get("name") or es.get("shop_name") or sid,
                "logoUrl": es.get("logo_url"),
                "bannerUrl": es.get("banner_url"),
                "productCount": prod_counts.get(sid, 0),
                "rating": es.get("rating", 4.9),
            }
        )

    total = len(enriched_shops)
    total_pages = max(1, (total + pageSize - 1) // pageSize)
    start = (page - 1) * pageSize
    paged = enriched_shops[start : start + pageSize]
    return {
        "shops": paged,
        "items": paged,
        "count": len(paged),
        "total": total,
        "pagination": {
            "page": page,
            "pageSize": pageSize,
            "total": total,
            "totalPages": total_pages,
        },
    }


@router.get("/shops/{shop_id}")
def get_shop_detail(
    shop_id: str,
    companyId: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=12, ge=1, le=100),
    sortBy: str = Query(default="default"),
):
    """Get storefront profile + active approved products for a specific shop."""
    db = get_db()
    shop = db.get_item("Shops", {"pk": f"SHOP#{shop_id}", "sk": "PROFILE"})
    if not shop:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy cửa hàng {shop_id}.")
    if shop.get("status") != "ACTIVE":
        raise HTTPException(status_code=403, detail=f"Cửa hàng {shop_id} đang tạm ngưng hoạt động.")

    es = enrich_shop_media(shop)
    shop_out = {
        **es,
        "shopId": es["shop_id"],
        "name": es.get("name") or es.get("shop_name") or es["shop_id"],
        "logoUrl": es.get("logo_url"),
        "bannerUrl": es.get("banner_url"),
        "rating": es.get("rating", 4.9),
    }

    products_resp = list_products(
        shopId=shop_id,
        categoryId=None,
        search=None,
        companyId=companyId,
        qty=None,
        minPrice=None,
        maxPrice=None,
        page=page,
        pageSize=pageSize,
        sortBy=sortBy,
    )
    return {
        "shop": shop_out,
        "products": products_resp["products"],
        "pagination": products_resp["pagination"],
    }


@router.get("/products")
def list_products(
    shopId: Optional[str] = Query(default=None),
    categoryId: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    companyId: Optional[str] = Query(default=None),
    qty: Optional[int] = Query(default=None, ge=1),
    minPrice: Optional[float] = Query(default=None, ge=0),
    maxPrice: Optional[float] = Query(default=None, ge=0),
    sortBy: str = Query(default="default"),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=12, ge=1, le=100),
):
    """
    List approved products with real inventory, media, pagination & 4-tier resolvedPrice.
    Automatically hides products belonging to SUSPENDED shops (FR-11) or non-APPROVED products.
    """
    db = get_db()
    from backend.api.flash_sales import get_or_set_products_cache

    def _load_active_catalog() -> Dict[str, Any]:
        shops = {
            s["shop_id"]: s for s in db.scan("Shops") if s.get("status") == "ACTIVE"
        }
        prods = db.scan("Products_Catalog")
        return {"shops": shops, "products": prods}

    cached, _cache_hit, _cache_ms = get_or_set_products_cache("active_catalog", _load_active_catalog)
    active_shops = cached["shops"]
    products = cached["products"]
    results: List[Dict[str, Any]] = []

    q_lower = search.strip().lower() if search else None

    for raw_prod in products:
        prod = enrich_product_media(raw_prod)
        sid = prod["shop_id"]
        if sid not in active_shops:
            continue
        if prod.get("approval_status", "APPROVED") != "APPROVED":
            continue
        if prod.get("status", "ACTIVE") != "ACTIVE":
            continue
        if shopId and sid != shopId:
            continue
        if categoryId and prod.get("category_id") != categoryId:
            continue
        if q_lower and (
            q_lower not in prod["name"].lower() and q_lower not in prod["sku_code"].lower()
        ):
            continue

        wh = prod.get("default_warehouse", "WH-HCM")
        stock = db.get_item(
            "Inventory_Stock",
            {"pk": f"SKU#{sid}#{prod['sku_code']}", "sk": f"WAREHOUSE#{wh}"},
        )
        available_qty = int(stock["available_qty"]) if stock else 0
        locked_qty = int(stock["locked_qty"]) if stock else 0

        eval_qty = qty if qty is not None else int(prod.get("moq", 1))
        resolved = resolve_unit_price(product=prod, qty=eval_qty, company_id=companyId, db=db)

        if minPrice is not None and resolved["unitPrice"] < minPrice:
            continue
        if maxPrice is not None and resolved["unitPrice"] > maxPrice:
            continue

        results.append(
            {
                "productId": prod.get("product_id") or prod["sku_code"],
                "skuCode": prod["sku_code"],
                "shopId": sid,
                "shopName": active_shops[sid].get("name") or active_shops[sid].get("shop_name") or sid,
                "categoryId": prod.get("category_id"),
                "name": prod["name"],
                "unit": prod["unit"],
                "moq": prod["moq"],
                "orderIncrement": prod["order_increment"],
                "basePrice": prod["base_price"],
                "vatRate": prod.get("vat_rate", 0.10),
                "tieredPrices": prod.get("tiered_prices", []),
                "defaultWarehouse": wh,
                "availableQty": available_qty,
                "lockedQty": locked_qty,
                "resolvedPrice": resolved["unitPrice"],
                "priceSource": resolved["priceSource"],
                "tierLevel": resolved["tierLevel"],
                "discountPct": resolved["discountPct"],
                "imageUrl": prod.get("image_url"),
                "galleryUrls": prod.get("gallery_urls", []),
                "approvalStatus": prod.get("approval_status", "APPROVED"),
                "description": prod.get("description", ""),
                "specs": prod.get("specs", {}),
                "createdAt": prod.get("created_at", 0),
            }
        )

    if sortBy == "price_asc":
        results.sort(key=lambda p: (p["resolvedPrice"], p["skuCode"]))
    elif sortBy == "price_desc":
        results.sort(key=lambda p: (-p["resolvedPrice"], p["skuCode"]))
    elif sortBy == "newest":
        results.sort(key=lambda p: (-int(p.get("createdAt") or 0), p["skuCode"]))
    else:
        results.sort(key=lambda p: (p["shopId"], p["skuCode"]))

    total = len(results)
    total_pages = max(1, (total + pageSize - 1) // pageSize)
    start = (page - 1) * pageSize
    paged = results[start : start + pageSize]
    return {
        "products": paged,
        "items": paged,
        "count": len(paged),
        "total": total,
        "pagination": {
            "page": page,
            "pageSize": pageSize,
            "total": total,
            "totalPages": total_pages,
        },
    }


@router.get("/products/{sku_code}")
def get_product_detail(
    sku_code: str,
    companyId: Optional[str] = Query(default=None),
    qty: Optional[int] = Query(default=None, ge=1),
):
    """Get detailed product info, MOQ/increment rules, tiered pricing table, and real stock."""
    db = get_db()
    prod = db.get_item("Products_Catalog", {"pk": f"PROD#{sku_code}", "sk": f"SKU#{sku_code}"})
    if not prod:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy sản phẩm {sku_code}.")

    shop = db.get_item("Shops", {"pk": f"SHOP#{prod['shop_id']}", "sk": "PROFILE"})
    if not shop or shop.get("status") != "ACTIVE":
        raise HTTPException(status_code=403, detail=f"Sản phẩm {sku_code} thuộc cửa hàng đang tạm ngưng.")

    prod = enrich_product_media(prod)
    shop = enrich_shop_media(shop)
    wh = prod.get("default_warehouse", "WH-HCM")
    stock = db.get_item(
        "Inventory_Stock",
        {"pk": f"SKU#{prod['shop_id']}#{sku_code}", "sk": f"WAREHOUSE#{wh}"},
    )
    eval_qty = qty if qty is not None else int(prod.get("moq", 1))
    resolved = resolve_unit_price(product=prod, qty=eval_qty, company_id=companyId, db=db)

    return {
        "productId": prod.get("product_id") or prod["sku_code"],
        "skuCode": prod["sku_code"],
        "shopId": prod["shop_id"],
        "shopName": shop.get("name") or shop.get("shop_name") or prod["shop_id"],
        "shopLogoUrl": shop.get("logo_url"),
        "shopBannerUrl": shop.get("banner_url"),
        "categoryId": prod.get("category_id"),
        "name": prod["name"],
        "unit": prod["unit"],
        "moq": prod["moq"],
        "orderIncrement": prod["order_increment"],
        "basePrice": prod["base_price"],
        "vatRate": prod.get("vat_rate", 0.10),
        "tieredPrices": prod.get("tiered_prices", []),
        "defaultWarehouse": wh,
        "availableQty": int(stock["available_qty"]) if stock else 0,
        "lockedQty": int(stock["locked_qty"]) if stock else 0,
        "resolvedPrice": resolved["unitPrice"],
        "priceSource": resolved["priceSource"],
        "tierLevel": resolved["tierLevel"],
        "discountPct": resolved["discountPct"],
        "imageUrl": prod.get("image_url"),
        "galleryUrls": prod.get("gallery_urls", []),
        "approvalStatus": prod.get("approval_status", "APPROVED"),
        "description": prod.get("description", ""),
        "specs": prod.get("specs", {}),
    }


@router.post("/carts/price")
def price_cart(req: CartPriceRequest):
    """Calculate multi-shop cart totals, validate MOQ/increment, and resolve 4-tier pricing."""
    db = get_db()
    try:
        items_payload = [item.model_dump() for item in req.items]
        return calculate_cart_pricing(
            items=items_payload,
            company_id=req.companyId,
            voucher_codes=req.voucherCodes,
            db=db,
        )
    except PricingError as exc:
        http_status = 422 if exc.code in ("MOQ_VIOLATION", "SHOP_NOT_ACTIVE") else 400
        raise HTTPException(
            status_code=http_status,
            detail={"code": exc.code, "message": exc.message, **exc.details},
        ) from exc
