"""AI Semantic Search, Procurement Copilot & Cross-Shop Recommendations (FR-70..73, TC-16)."""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, get_current_user
from backend.common.contracts import (
    CartLineItemDTO,
    VoucherApplyRequest,
    apply_vouchers_contract,
)
from backend.common.errors import ShopNotActiveError, ValidationError, VoucherInvalidError
from backend.database.client import BaseDatabaseClient, get_db

router = APIRouter(prefix="/api/v1", tags=["AI & Recommendations"])

# Semantic keyword dictionary (accent-stripped lowercase Vietnamese + English)
_CATEGORY_SYNONYMS: dict[str, set[str]] = {
    "PRINTING": {
        "in", "in an", "may in", "muc", "muc in", "laser", "hp", "canon", "toner",
        "ink", "printer", "phong in", "sao chup", "van ban", "photocopy",
    },
    "STATIONERY": {
        "giay", "giay in", "giay a4", "a4", "double a", "but", "but bi", "thien long",
        "bia", "bia cong", "kep", "kep buom", "ho so", "van phong pham", "vpp",
        "giay to", "tai lieu", "so sach", "stationery", "paper", "pen", "file",
    },
    "FURNITURE": {
        "ghe", "cong thai hoc", "ergonomic", "ergo", "noi that", "cho ngoi",
        "van phong", "setup", "nhan vien", "nhan vien moi", "ban ghe", "chair",
    },
    "SAFETY": {
        "mu", "non", "bao ho", "gang tay", "kho", "kho van", "an toan",
        "cong truong", "lao dong", "nha xuong", "safety", "helmet", "glove",
    },
}


class AiSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=10, ge=1, le=50)


class ProcurementCopilotRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=1000)
    budget: int | None = Field(default=None, gt=0)


def _strip_accents_lower(text: str) -> str:
    """Lowercase and strip Vietnamese diacritics while preserving '.' and ',' inside numbers."""
    replaced = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", replaced)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn").lower()


def _normalize_vi(text: str) -> str:
    """Lowercase, strip Vietnamese diacritics and punctuation for semantic token matching."""
    no_accents = _strip_accents_lower(text)
    cleaned = re.sub(r"[^a-z0-9\s]", " ", no_accents)
    return re.sub(r"\s+", " ", cleaned).strip()


def _get_active_shop_map(db: BaseDatabaseClient) -> dict[str, dict[str, Any]]:
    return {
        s["shop_id"]: s
        for s in db.scan("Shops")
        if s.get("status") == "ACTIVE" and s.get("shop_id")
    }


def _get_active_products(db: BaseDatabaseClient) -> list[dict[str, Any]]:
    active_shops = _get_active_shop_map(db)
    return [
        p for p in db.scan("Products_Catalog")
        if p.get("shop_id") in active_shops
    ]


def _resolve_tiered_unit_price(product: dict[str, Any], qty: int) -> tuple[int, int]:
    """Return (resolved_unit_price, discount_pct) matching 07-seed-data.md tiered pricing."""
    base_price = int(product["base_price"])
    best_price = base_price
    best_pct = 0
    for tier in product.get("tiered_prices") or []:
        min_q = int(tier.get("min_qty", 0))
        max_q = tier.get("max_qty")
        if qty >= min_q and (max_q is None or qty <= int(max_q)):
            best_price = int(tier["unit_price"])
            best_pct = int(tier.get("discount_pct", 0))
    return best_price, best_pct


def _align_to_moq(target_qty: int, moq: int, increment: int) -> int:
    """Align quantity to satisfy FR-21: qty >= moq and (qty - moq) % increment == 0."""
    if target_qty <= moq:
        return moq
    steps = math.ceil((target_qty - moq) / increment)
    return moq + steps * increment


def _cap_qty_to_stock(qty: int, stock_qty: int, moq: int, increment: int) -> int | None:
    """Cap requested qty to available stock while staying aligned to MOQ & increment."""
    if stock_qty < moq:
        return None
    if qty <= stock_qty:
        return qty
    max_steps = (stock_qty - moq) // increment
    return moq + max_steps * increment


def _parse_budget_from_prompt(raw_prompt: str) -> int | None:
    """Extract VND budget accurately from prompts like '20.5 triệu', '15,5tr', '800k', '20.000.000đ'."""
    text = _strip_accents_lower(raw_prompt)

    m_tr = re.search(r"(\d+(?:[.,]\d{1,2})?)\s*(?:trieu|tr)\b", text)
    if m_tr:
        val = float(m_tr.group(1).replace(",", "."))
        return int(round(val * 1_000_000))

    m_ty = re.search(r"(\d+(?:[.,]\d{1,2})?)\s*ty\b", text)
    if m_ty:
        val = float(m_ty.group(1).replace(",", "."))
        return int(round(val * 1_000_000_000))

    m_k = re.search(r"(\d+(?:[.,]\d{1,2})?)\s*(?:nghin|ngan|k)\b", text)
    if m_k:
        val = float(m_k.group(1).replace(",", "."))
        return int(round(val * 1_000))

    # Dot/comma-grouped integer VND (e.g. 20.000.000 or 20,000,000)
    m_grouped = re.search(r"\b(\d{1,3}(?:[.,]\d{3}){2,3})\b", text)
    if m_grouped:
        return int(re.sub(r"[.,]", "", m_grouped.group(1)))

    # Plain large integer (e.g. 20000000)
    m_plain = re.search(r"\b(\d{6,10})\b", text)
    if m_plain:
        return int(m_plain.group(1))
    return None


def _parse_headcount_from_prompt(prompt_norm: str) -> int:
    m_people = re.search(r"(\d+)\s*(?:nhan vien|nguoi|staff|cho ngoi|ghe)\b", prompt_norm)
    if m_people:
        return max(1, int(m_people.group(1)))
    return 10


def _detect_focus_area(prompt_norm: str) -> str:
    has_safety = any(kw in prompt_norm for kw in ("bao ho", "kho van", "cong truong", "mu bao ho", "gang tay"))
    has_print = any(kw in prompt_norm for kw in ("phong in", "may in", "in an", "muc in"))
    has_office = any(kw in prompt_norm for kw in ("nhan vien", "van phong", "setup", "cho ngoi", "ghe"))

    if has_safety and not has_office:
        return "SAFETY"
    if has_print and not has_office:
        return "PRINTING"
    return "OFFICE_SETUP"


def semantic_search(
    query: str,
    *,
    limit: int = 10,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """AI Semantic Search matching Vietnamese natural intent across active shops."""
    norm_q = _normalize_vi(query)
    if not norm_q:
        raise ValidationError("Search query cannot be blank")

    client = db or get_db()
    products = _get_active_products(client)
    tokens = set(norm_q.split())

    # Detect matched categories from synonyms using exact word/phrase boundaries
    matched_categories: dict[str, list[str]] = {}
    for cat, synonyms in _CATEGORY_SYNONYMS.items():
        hits: list[str] = []
        for syn in synonyms:
            if " " in syn:
                if re.search(rf"\b{re.escape(syn)}\b", norm_q):
                    hits.append(syn)
            elif syn in tokens:
                hits.append(syn)
        if hits:
            matched_categories[cat] = hits

    scored: list[dict[str, Any]] = []
    for p in products:
        p_name_norm = _normalize_vi(p.get("name", ""))
        p_sku_norm = _normalize_vi(p.get("sku_code", ""))
        cat_id = str(p.get("category_id", "")).upper()

        score = 0
        matched_kws: list[str] = []

        # Direct token hits on product name / SKU
        for tok in tokens:
            if len(tok) < 2:
                continue
            if tok in p_sku_norm:
                score += 40
                matched_kws.append(tok)
            elif tok in p_name_norm:
                score += 25
                matched_kws.append(tok)

        # Semantic category synonym hit
        if cat_id in matched_categories:
            cat_hits = matched_categories[cat_id]
            score += 30 + min(20, len(cat_hits) * 5)
            matched_kws.extend(cat_hits[:3])

        if score > 0:
            scored.append(
                {
                    "skuCode": p["sku_code"],
                    "shopId": p["shop_id"],
                    "categoryId": cat_id,
                    "name": p["name"],
                    "unit": p["unit"],
                    "moq": int(p["moq"]),
                    "orderIncrement": int(p["order_increment"]),
                    "basePrice": int(p["base_price"]),
                    "vatRate": float(p.get("vat_rate", 0.10)),
                    "stockQty": int(p.get("stock_qty", 0)),
                    "relevanceScore": min(100, score),
                    "matchedKeywords": sorted(set(matched_kws)),
                }
            )

    scored.sort(key=lambda r: (-r["relevanceScore"], r["basePrice"]))
    top_results = scored[:limit]
    matched_skus = {r["skuCode"] for r in top_results}

    # Suggest related cross-shop bundles
    bundles = list_frequently_bought_together(db=client)["bundles"]
    related_bundles = [
        b for b in bundles
        if any(item["skuCode"] in matched_skus for item in b["items"])
    ]

    return {
        "query": query,
        "normalizedQuery": norm_q,
        "detectedCategories": list(matched_categories.keys()),
        "totalMatched": len(top_results),
        "results": top_results,
        "relatedBundles": related_bundles,
    }


def _try_suggest_vouchers(
    company_id: str,
    line_items: list[CartLineItemDTO],
    db: BaseDatabaseClient,
) -> list[dict[str, Any]]:
    """Test eligible platform + shop vouchers via Contract C1 to suggest savings."""
    suggestions: list[dict[str, Any]] = []
    shop_ids = {item.shop_id for item in line_items}

    # Find best eligible shop voucher per shop
    best_shop_codes: dict[str, str] = {}
    for shop_id in shop_ids:
        shop_vouchers = db.query("Shop_Vouchers", f"SHOP#{shop_id}", sk_prefix="VOUCHER#")
        for sv in shop_vouchers:
            code = sv.get("code")
            if not code:
                continue
            try:
                res = apply_vouchers_contract(
                    VoucherApplyRequest(
                        company_id=company_id,
                        items=line_items,
                        shop_voucher_codes={shop_id: code},
                    )
                )
                if res.shop_discount_total > 0:
                    best_shop_codes[shop_id] = code
                    break
            except (VoucherInvalidError, ShopNotActiveError):
                continue

    # Try platform vouchers (prefer OFFICEHUB10 then FREESHIP50)
    chosen_platform: str | None = None
    best_result = None
    for p_code in ("OFFICEHUB10", "FREESHIP50"):
        try:
            res = apply_vouchers_contract(
                VoucherApplyRequest(
                    company_id=company_id,
                    items=line_items,
                    platform_voucher_code=p_code,
                    shop_voucher_codes=best_shop_codes,
                )
            )
            chosen_platform = p_code
            best_result = res
            break
        except (VoucherInvalidError, ShopNotActiveError):
            continue

    if best_result is None and best_shop_codes:
        try:
            best_result = apply_vouchers_contract(
                VoucherApplyRequest(
                    company_id=company_id,
                    items=line_items,
                    shop_voucher_codes=best_shop_codes,
                )
            )
        except (VoucherInvalidError, ShopNotActiveError):
            best_result = None

    if best_result and best_result.applied_vouchers:
        for av in best_result.applied_vouchers:
            suggestions.append(
                {
                    "scope": av.scope,
                    "code": av.code,
                    "shopId": av.shop_id,
                    "estimatedSavings": av.discount_amount,
                }
            )
    elif chosen_platform:
        suggestions.append({"scope": "PLATFORM", "code": chosen_platform, "shopId": None, "estimatedSavings": 0})

    return suggestions


def run_procurement_copilot(
    prompt: str,
    *,
    explicit_budget: int | None = None,
    company_id: str = "COMP-001",
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """AI Procurement Copilot: parse natural prompt -> build MOQ-compliant multi-shop combo <= budget."""
    norm_prompt = _normalize_vi(prompt)
    if not norm_prompt:
        raise ValidationError("Copilot prompt cannot be blank")

    budget = explicit_budget if explicit_budget is not None else (_parse_budget_from_prompt(prompt) or 20_000_000)
    headcount = _parse_headcount_from_prompt(norm_prompt)
    focus = _detect_focus_area(norm_prompt)

    client = db or get_db()
    products_by_sku = {p["sku_code"]: p for p in _get_active_products(client)}

    # Prioritized candidate plans by business intent (representing up to 3 shops)
    if focus == "PRINTING":
        candidate_plan = [
            ("PRN-HP404DN", 1),
            ("TONER-HP78A", 2),
            ("A4-DD70", max(5, headcount)),
            ("FILE-BIA7", 20),
        ]
    elif focus == "SAFETY":
        candidate_plan = [
            ("HELMET-SAFE", max(20, headcount)),
            ("GLOVE-PU", max(5, math.ceil(headcount / 3))),
            ("CLIP-32", 12),
        ]
    else:
        # OFFICE_SETUP: balanced combo spanning all 3 shops (Hoang Gia, Minh Long, An Phat)
        candidate_plan = [
            ("CHAIR-ERGO", 3),          # SHOP-HOANGGIA (MOQ=3)
            ("A4-DD70", 10),            # SHOP-ANPHAT (MOQ=5, tier 10 -> -5%)
            ("PEN-TL027", 10),          # SHOP-ANPHAT (MOQ=10 -> -5%)
            ("FILE-BIA7", 20),          # SHOP-ANPHAT (MOQ=20 -> -5%)
            ("INK-CAN325", 2),          # SHOP-MINHLONG (MOQ=2)
            ("CLIP-32", 12),            # SHOP-ANPHAT (MOQ=12)
        ]

    selected: list[dict[str, Any]] = []
    running_total = 0

    for sku_code, desired_qty in candidate_plan:
        prod = products_by_sku.get(sku_code)
        if prod is None:
            continue
        moq = int(prod["moq"])
        inc = int(prod["order_increment"])
        stock_qty = int(prod.get("stock_qty", 0))
        qty = _cap_qty_to_stock(_align_to_moq(desired_qty, moq, inc), stock_qty, moq, inc)
        if qty is None:
            continue
        unit_price, discount_pct = _resolve_tiered_unit_price(prod, qty)
        line_sub = unit_price * qty
        vat_amt = int(round(line_sub * float(prod.get("vat_rate", 0.10))))
        line_total = line_sub + vat_amt

        # If desired qty exceeds remaining budget, try dropping to minimum MOQ
        if running_total + line_total > budget and qty > moq:
            qty = moq
            unit_price, discount_pct = _resolve_tiered_unit_price(prod, qty)
            line_sub = unit_price * qty
            vat_amt = int(round(line_sub * float(prod.get("vat_rate", 0.10))))
            line_total = line_sub + vat_amt

        if running_total + line_total <= budget:
            selected.append(
                {
                    "shopId": prod["shop_id"],
                    "skuCode": sku_code,
                    "name": prod["name"],
                    "unit": prod["unit"],
                    "qty": qty,
                    "moq": moq,
                    "orderIncrement": inc,
                    "basePrice": int(prod["base_price"]),
                    "unitPrice": unit_price,
                    "discountPct": discount_pct,
                    "lineSubtotal": line_sub,
                    "vatAmount": vat_amt,
                    "lineTotalWithVat": line_total,
                }
            )
            running_total += line_total

    # Second pass: if OFFICE_SETUP has leftover budget and headcount > 3, scale up CHAIR-ERGO within budget & stock
    for item in selected:
        if item["skuCode"] == "CHAIR-ERGO" and item["qty"] < headcount:
            prod = products_by_sku["CHAIR-ERGO"]
            max_allowed = min(headcount, int(prod.get("stock_qty", 0)))
            while item["qty"] + 1 <= max_allowed:
                next_qty = item["qty"] + 1
                next_up, next_pct = _resolve_tiered_unit_price(prod, next_qty)
                next_sub = next_up * next_qty
                next_vat = int(round(next_sub * float(prod.get("vat_rate", 0.10))))
                next_total = next_sub + next_vat
                delta = next_total - item["lineTotalWithVat"]
                if running_total + delta <= budget:
                    item["qty"] = next_qty
                    item["unitPrice"] = next_up
                    item["discountPct"] = next_pct
                    item["lineSubtotal"] = next_sub
                    item["vatAmount"] = next_vat
                    item["lineTotalWithVat"] = next_total
                    running_total += delta
                else:
                    break

    subtotal_before_vat = sum(i["lineSubtotal"] for i in selected)
    vat_total = sum(i["vatAmount"] for i in selected)
    estimated_total = subtotal_before_vat + vat_total

    grouped_by_shop: dict[str, list[dict[str, Any]]] = {}
    for item in selected:
        grouped_by_shop.setdefault(item["shopId"], []).append(item)

    dto_items = [
        CartLineItemDTO(
            shop_id=i["shopId"],
            sku_code=i["skuCode"],
            qty=i["qty"],
            unit_price=i["unitPrice"],
            line_subtotal=i["lineSubtotal"],
        )
        for i in selected
    ]
    suggested_vouchers = _try_suggest_vouchers(company_id, dto_items, client) if dto_items else []

    one_click_cart = [
        {"shopId": i["shopId"], "skuCode": i["skuCode"], "qty": i["qty"]}
        for i in selected
    ]

    shop_count = len(grouped_by_shop)
    explanation = (
        f"AI Copilot đã tối ưu combo gồm {len(selected)} mã sản phẩm từ {shop_count} cửa hàng "
        f"cho quy mô {headcount} nhân sự (ngân sách trần {budget:,}đ). "
        f"Tổng dự kiến đã gồm VAT: {estimated_total:,}đ (còn dư {max(0, budget - estimated_total):,}đ), "
        f"toàn bộ số lượng đều đạt MOQ và hưởng chiết khấu bậc thang."
    )

    return {
        "prompt": prompt,
        "parsedIntent": {
            "budget": budget,
            "headcount": headcount,
            "focusArea": focus,
        },
        "recommendedItems": selected,
        "groupedByShop": grouped_by_shop,
        "subtotalBeforeVat": subtotal_before_vat,
        "vatTotal": vat_total,
        "estimatedTotal": estimated_total,
        "budgetRemaining": max(0, budget - estimated_total),
        "suggestedVouchers": suggested_vouchers,
        "oneClickCartPayload": one_click_cart,
        "explanation": explanation,
    }


def list_frequently_bought_together(
    *,
    sku_code: str | None = None,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Return enriched Cross-Shop Bundles from System_Config filtered to active shops."""
    client = db or get_db()
    products_by_sku = {p["sku_code"]: p for p in _get_active_products(client)}
    raw_bundles = client.query("System_Config", "CONFIG#BUNDLES", sk_prefix="BUNDLE#")

    norm_filter = sku_code.strip().upper() if sku_code else None
    enriched_bundles: list[dict[str, Any]] = []

    for b in raw_bundles:
        items_out: list[dict[str, Any]] = []
        bundle_total = 0
        all_active = True
        for comp in b.get("items") or []:
            sku = comp["sku_code"]
            prod = products_by_sku.get(sku)
            if prod is None:
                all_active = False
                break
            qty = int(comp["qty"])
            unit_price, discount_pct = _resolve_tiered_unit_price(prod, qty)
            line_sub = unit_price * qty
            bundle_total += line_sub
            items_out.append(
                {
                    "skuCode": sku,
                    "shopId": prod["shop_id"],
                    "name": prod["name"],
                    "qty": qty,
                    "unitPrice": unit_price,
                    "discountPct": discount_pct,
                    "lineSubtotal": line_sub,
                }
            )
        if not all_active:
            continue
        if norm_filter and not any(i["skuCode"] == norm_filter for i in items_out):
            continue

        enriched_bundles.append(
            {
                "bundleId": b["bundle_id"],
                "name": b["name"],
                "shops": b["shops"],
                "benefit": b.get("benefit", ""),
                "estimatedSubtotal": bundle_total,
                "items": items_out,
            }
        )

    return {"count": len(enriched_bundles), "bundles": enriched_bundles}


def list_recommendations_for_you(
    user: CurrentUser,
    *,
    limit: int = 6,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Return personalized product recommendations driven by Customer_Behavior_Events (CDP)."""
    client = db or get_db()
    products = _get_active_products(client)
    events = client.query("Customer_Behavior_Events", f"COMP#{user.company_id}", sk_prefix="EVT#", ascending=False)

    cat_weights: dict[str, int] = {}
    sku_weights: dict[str, int] = {}
    event_scores = {"PURCHASE": 5, "ADD_CART": 4, "ABANDON": 3, "VIEW": 2, "SEARCH": 2}

    for ev in events:
        w = event_scores.get(str(ev.get("event_type", "")).upper(), 1)
        if ev.get("category_id"):
            cat = str(ev["category_id"]).upper()
            cat_weights[cat] = cat_weights.get(cat, 0) + w
        if ev.get("sku_code"):
            sku = str(ev["sku_code"]).upper()
            sku_weights[sku] = sku_weights.get(sku, 0) + w

    ranked: list[dict[str, Any]] = []
    for p in products:
        sku = p["sku_code"]
        cat = str(p.get("category_id", "")).upper()
        affinity = sku_weights.get(sku, 0) * 3 + cat_weights.get(cat, 0) * 2
        reason = (
            f"Phù hợp với nhóm {cat} công ty bạn vừa quan tâm"
            if affinity > 0
            else f"Sản phẩm bán chạy từ {p['shop_id']}"
        )
        ranked.append(
            {
                "skuCode": sku,
                "shopId": p["shop_id"],
                "categoryId": cat,
                "name": p["name"],
                "basePrice": int(p["base_price"]),
                "moq": int(p["moq"]),
                "affinityScore": affinity,
                "reason": reason,
            }
        )

    ranked.sort(key=lambda x: (-x["affinityScore"], x["shopId"], x["basePrice"]))
    return {
        "companyId": user.company_id,
        "behaviorEventsAnalyzed": len(events),
        "recommendations": ranked[:limit],
    }


# ----------------------------------------------------------------------
# REST API Endpoints
# ----------------------------------------------------------------------
@router.post("/ai/search")
def api_ai_search(payload: AiSearchRequest) -> dict[str, Any]:
    return semantic_search(payload.query, limit=payload.limit)


@router.post("/ai/procurement-copilot")
def api_procurement_copilot(
    payload: ProcurementCopilotRequest,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    return run_procurement_copilot(
        payload.prompt,
        explicit_budget=payload.budget,
        company_id=user.company_id,
    )


@router.get("/recommendations/frequently-bought-together")
def api_frequently_bought_together(sku_code: str | None = Query(default=None)) -> dict[str, Any]:
    return list_frequently_bought_together(sku_code=sku_code)


@router.get("/recommendations/for-you")
def api_recommendations_for_you(
    limit: int = Query(default=6, ge=1, le=20),
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    return list_recommendations_for_you(user, limit=limit)
