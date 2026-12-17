"""
4-Tier B2B Pricing Engine & Multi-Shop Cart Calculator for OfficeHub B2B.

Price Resolution Priority (highest -> lowest):
  Tier 1: Accepted & unexpired RFQ Quote (`RFQ_Quotes`)
  Tier 2: Active & unexpired Contract Price (`Contract_Prices`)
  Tier 3: Volume Tiered Discount (`Products_Catalog.tiered_prices`)
  Tier 4: Base List Price (`Products_Catalog.base_price`)

Integration Contract #1 with Person B:
  `apply_vouchers(cart, voucher_codes)` hook is invoked when Person B's
  voucher module is available; otherwise voucher discount defaults to 0.
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional

from backend.common.db import LocalDynamoDBStore, get_db
from backend.common.moq import validate_moq_and_increment


class PricingError(Exception):
    """Raised when cart pricing fails validation (e.g. suspended shop, unknown SKU, MOQ)."""

    def __init__(self, code: str, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


def resolve_unit_price(
    product: Dict[str, Any],
    qty: int,
    company_id: Optional[str] = None,
    db: Optional[LocalDynamoDBStore] = None,
) -> Dict[str, Any]:
    """
    Resolve effective unit price for a SKU using the 4-tier priority chain
    directly against the database tables (no hardcoded overrides).
    """
    store = db or get_db()
    now = int(time.time())
    sku_code = product["sku_code"]
    shop_id = product["shop_id"]
    base_price = int(product["base_price"])

    # Tier 1: RFQ_Quotes (ACCEPTED & unexpired & qty >= min_qty)
    if company_id:
        rfq_quotes = store.query(
            "RFQ_Quotes",
            pk=f"COMP#{company_id}",
            sk_prefix="RFQ#",
            filter_fn=lambda q: (
                q.get("sku_code") == sku_code
                and q.get("shop_id") == shop_id
                and q.get("status") == "ACCEPTED"
                and int(q.get("valid_until", 0)) > now
                and qty >= int(q.get("min_qty", 1))
            ),
        )
        if rfq_quotes:
            best_rfq = min(rfq_quotes, key=lambda q: int(q["quoted_price"]))
            resolved = int(best_rfq["quoted_price"])
            return {
                "unitPrice": resolved,
                "basePrice": base_price,
                "priceSource": "RFQ_QUOTE",
                "tierLevel": 1,
                "discountPct": round((1 - resolved / base_price) * 100, 2) if base_price > 0 else 0,
                "referenceId": best_rfq.get("rfq_id"),
            }

        # Tier 2: Contract_Prices (ACTIVE & unexpired)
        contract = store.get_item(
            "Contract_Prices",
            {"pk": f"COMP#{company_id}", "sk": f"CONTRACT#{shop_id}#{sku_code}"},
        )
        if (
            contract
            and contract.get("status") == "ACTIVE"
            and int(contract.get("valid_until", 0)) > now
        ):
            resolved = int(contract["contract_price"])
            return {
                "unitPrice": resolved,
                "basePrice": base_price,
                "priceSource": "CONTRACT_PRICE",
                "tierLevel": 2,
                "discountPct": round((1 - resolved / base_price) * 100, 2) if base_price > 0 else 0,
                "referenceId": contract["sk"],
            }

    # Tier 3: Volume Tiered Prices
    matched_tier: Optional[Dict[str, Any]] = None
    for tier in product.get("tiered_prices", []):
        min_q = int(tier.get("min_qty", 0))
        max_q = tier.get("max_qty")
        if qty >= min_q and (max_q is None or qty <= int(max_q)):
            matched_tier = tier
            break

    if matched_tier is not None:
        resolved = int(matched_tier["unit_price"])
        return {
            "unitPrice": resolved,
            "basePrice": base_price,
            "priceSource": "TIERED_VOLUME",
            "tierLevel": 3,
            "discountPct": matched_tier.get("discount_pct", 0),
            "referenceId": f"TIER_{matched_tier['min_qty']}_{matched_tier.get('max_qty') or 'INF'}",
        }

    # Tier 4: Base List Price
    return {
        "unitPrice": base_price,
        "basePrice": base_price,
        "priceSource": "BASE_PRICE",
        "tierLevel": 4,
        "discountPct": 0,
        "referenceId": None,
    }


def apply_vouchers(
    cart_result: Dict[str, Any],
    voucher_codes: Optional[List[str]] = None,
    voucher_hook: Optional[Callable[[Dict[str, Any], List[str]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Integration Contract #1 with Person B:
    Applies platform & shop vouchers via registered contract C1 (or explicit hook).
    """
    if not voucher_codes:
        cart_result.setdefault("voucherDiscount", 0)
        cart_result.setdefault("appliedVouchers", [])
        return cart_result

    if voucher_hook is not None:
        return voucher_hook(cart_result, voucher_codes)

    from backend.common.contracts import (
        CartLineItemDTO,
        VoucherApplyRequest,
        apply_vouchers_contract,
    )
    from backend.common.db import get_db as _get_db

    store = _get_db()
    platform_code: Optional[str] = None
    shop_codes: Dict[str, str] = {}
    for raw_code in voucher_codes:
        code = str(raw_code).strip().upper()
        if not code:
            continue
        pv = store.get_item("Platform_Vouchers", {"pk": f"VOUCHER#{code}", "sk": "META"})
        if pv:
            platform_code = code
            continue
        sv_rows = store.scan(
            "Shop_Vouchers",
            filter_fn=lambda v, c=code: str(v.get("code", "")).upper() == c,
        )
        if sv_rows:
            shop_id = sv_rows[0].get("shop_id")
            if shop_id:
                shop_codes[str(shop_id)] = code
                continue
        if platform_code is None:
            platform_code = code

    line_items = [
        CartLineItemDTO(
            shop_id=str(it["shopId"]),
            sku_code=str(it["skuCode"]),
            qty=int(it["qty"]),
            unit_price=int(it["unitPrice"]),
            line_subtotal=int(it["lineSubtotal"]),
        )
        for it in cart_result.get("items", [])
    ]
    req = VoucherApplyRequest(
        company_id=str(cart_result.get("companyId") or "COMP-001"),
        items=line_items,
        platform_voucher_code=platform_code,
        shop_voucher_codes=shop_codes,
    )
    res = apply_vouchers_contract(req)
    cart_result["voucherDiscount"] = res.total_discount
    cart_result["appliedVouchers"] = [v.model_dump() for v in res.applied_vouchers]
    cart_result["grandTotal"] = max(0, int(cart_result.get("grandTotal", 0)) - res.total_discount)
    return cart_result


def calculate_cart_pricing(
    items: List[Dict[str, Any]],
    company_id: Optional[str] = None,
    voucher_codes: Optional[List[str]] = None,
    db: Optional[LocalDynamoDBStore] = None,
    voucher_hook: Optional[Callable[[Dict[str, Any], List[str]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Calculate multi-shop B2B cart totals:
    - Looks up each SKU in `Products_Catalog` and shop in `Shops`
    - Rejects unknown SKUs or `SUSPENDED` shops (FR-11)
    - Validates MOQ & order_increment per SKU
    - Resolves 4-tier unit price, computes line subtotal & VAT, groups by shop
    """
    if not items:
        raise PricingError("EMPTY_CART", "Giỏ hàng không được để trống.")

    store = db or get_db()
    shop_groups: Dict[str, Dict[str, Any]] = {}
    priced_items: List[Dict[str, Any]] = []
    validation_errors: List[Dict[str, Any]] = []

    for raw in items:
        sku_code = raw.get("skuCode") or raw.get("sku_code")
        qty = raw.get("qty")
        warehouse_id = raw.get("warehouseId") or raw.get("warehouse_id")

        product = store.get_item("Products_Catalog", {"pk": f"PROD#{sku_code}", "sk": f"SKU#{sku_code}"})
        if not product:
            raise PricingError("SKU_NOT_FOUND", f"Không tìm thấy sản phẩm SKU {sku_code}.")

        shop_id = product["shop_id"]
        shop = store.get_item("Shops", {"pk": f"SHOP#{shop_id}", "sk": "PROFILE"})
        if not shop or shop.get("status") != "ACTIVE":
            raise PricingError(
                "SHOP_NOT_ACTIVE",
                f"Cửa hàng {shop_id} hiện đang tạm ngưng hoạt động, không thể đặt hàng SKU {sku_code}.",
                {"shopId": shop_id, "skuCode": sku_code},
            )

        moq_check = validate_moq_and_increment(product, qty)
        if not moq_check.valid:
            validation_errors.append(moq_check.to_dict())
            continue

        resolved = resolve_unit_price(product=product, qty=qty, company_id=company_id, db=store)
        unit_price = resolved["unitPrice"]
        line_subtotal = unit_price * qty
        vat_rate = float(product.get("vat_rate", 0.10))
        line_vat = int(round(line_subtotal * vat_rate))
        line_total = line_subtotal + line_vat

        wh = warehouse_id or product.get("default_warehouse", "WH-HCM")
        stock = store.get_item(
            "Inventory_Stock",
            {"pk": f"SKU#{shop_id}#{sku_code}", "sk": f"WAREHOUSE#{wh}"},
        )
        available_qty = int(stock["available_qty"]) if stock else 0

        priced_line = {
            "skuCode": sku_code,
            "productName": product["name"],
            "unit": product["unit"],
            "shopId": shop_id,
            "shopName": shop.get("name") or shop.get("shop_name") or shop_id,
            "warehouseId": wh,
            "qty": qty,
            "moq": product["moq"],
            "orderIncrement": product["order_increment"],
            "availableQty": available_qty,
            "basePrice": resolved["basePrice"],
            "unitPrice": unit_price,
            "priceSource": resolved["priceSource"],
            "tierLevel": resolved["tierLevel"],
            "discountPct": resolved["discountPct"],
            "vatRate": vat_rate,
            "lineSubtotal": line_subtotal,
            "lineVat": line_vat,
            "lineTotal": line_total,
        }
        priced_items.append(priced_line)

        if shop_id not in shop_groups:
            shop_groups[shop_id] = {
                "shopId": shop_id,
                "shopName": shop.get("name") or shop.get("shop_name") or shop_id,
                "commissionRate": float(shop.get("commission_rate", 0.05)),
                "items": [],
                "subtotal": 0,
                "vatAmount": 0,
                "total": 0,
            }
        grp = shop_groups[shop_id]
        grp["items"].append(priced_line)
        grp["subtotal"] += line_subtotal
        grp["vatAmount"] += line_vat
        grp["total"] += line_total

    if validation_errors:
        raise PricingError(
            "MOQ_VIOLATION",
            "Một số sản phẩm không đạt điều kiện MOQ hoặc bước nhảy số lượng.",
            {"errors": validation_errors},
        )

    subtotal = sum(g["subtotal"] for g in shop_groups.values())
    vat_amount = sum(g["vatAmount"] for g in shop_groups.values())
    grand_total = subtotal + vat_amount

    result: Dict[str, Any] = {
        "companyId": company_id,
        "shopGroups": list(shop_groups.values()),
        "items": priced_items,
        "subtotal": subtotal,
        "vatAmount": vat_amount,
        "voucherDiscount": 0,
        "appliedVouchers": [],
        "grandTotal": grand_total,
    }

    return apply_vouchers(result, voucher_codes=voucher_codes, voucher_hook=voucher_hook)
