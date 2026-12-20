"""
Media seed constants and enrichment helpers for OfficeHub B2B (Task A1).
Maps all seeded shops, products, and homepage campaigns to local WebP assets
served under `/static/uploads/...`.
"""

from __future__ import annotations

from typing import Any, Dict, List

CAMPAIGN_MEDIA_MAP: Dict[str, str] = {
    "hero_main": "/static/uploads/campaigns/hero-main.webp",
    "flash_sale": "/static/uploads/campaigns/flash-sale-banner.webp",
    "promo_combo": "/static/uploads/campaigns/promo-combo.webp",
}

SHOP_MEDIA_MAP: Dict[str, Dict[str, str]] = {
    "SHOP-ANPHAT": {
        "logo_url": "/static/uploads/shops/SHOP-ANPHAT/logo.webp",
        "banner_url": "/static/uploads/shops/SHOP-ANPHAT/banner.webp",
    },
    "SHOP-MINHLONG": {
        "logo_url": "/static/uploads/shops/SHOP-MINHLONG/logo.webp",
        "banner_url": "/static/uploads/shops/SHOP-MINHLONG/banner.webp",
    },
    "SHOP-HOANGGIA": {
        "logo_url": "/static/uploads/shops/SHOP-HOANGGIA/logo.webp",
        "banner_url": "/static/uploads/shops/SHOP-HOANGGIA/banner.webp",
    },
    "SHOP-TEST-SUSPENDED": {
        "logo_url": "/static/uploads/shops/SHOP-TEST-SUSPENDED/logo.webp",
        "banner_url": "/static/uploads/shops/SHOP-TEST-SUSPENDED/banner.webp",
    },
}

_PRODUCT_SKUS: List[str] = [
    "A4-DD70",
    "PEN-TL027",
    "FILE-BIA7",
    "CLIP-32",
    "TONER-HP78A",
    "INK-CAN325",
    "PRN-HP404DN",
    "CHAIR-ERGO",
    "HELMET-SAFE",
    "GLOVE-PU",
    "SUSP-ITEM",
]

PRODUCT_MEDIA_MAP: Dict[str, Dict[str, Any]] = {
    sku: {
        "image_url": f"/static/uploads/products/{sku}/cover.webp",
        "gallery_urls": [
            f"/static/uploads/products/{sku}/gallery-1.webp",
            f"/static/uploads/products/{sku}/gallery-2.webp",
            f"/static/uploads/products/{sku}/gallery-3.webp",
        ],
    }
    for sku in _PRODUCT_SKUS
}


def enrich_shop_media(shop: Dict[str, Any]) -> Dict[str, Any]:
    """Attach default logo_url, banner_url, and status to a shop dict."""
    enriched = dict(shop)
    sid = enriched.get("shop_id", "")
    media = SHOP_MEDIA_MAP.get(sid, {})
    if not enriched.get("logo_url"):
        enriched["logo_url"] = media.get("logo_url", "/static/uploads/shops/SHOP-ANPHAT/logo.webp")
    if not enriched.get("banner_url"):
        enriched["banner_url"] = media.get("banner_url", "/static/uploads/shops/SHOP-ANPHAT/banner.webp")
    enriched.setdefault("status", "ACTIVE")
    return enriched


def enrich_product_media(prod: Dict[str, Any]) -> Dict[str, Any]:
    """Attach default image_url, gallery_urls, and approval_status to a product dict."""
    enriched = dict(prod)
    sku = enriched.get("sku_code", "")
    media = PRODUCT_MEDIA_MAP.get(sku, {})
    if not enriched.get("image_url"):
        enriched["image_url"] = media.get("image_url", "/static/uploads/products/A4-DD70/cover.webp")
    if not enriched.get("gallery_urls"):
        enriched["gallery_urls"] = list(
            media.get(
                "gallery_urls",
                [
                    "/static/uploads/products/A4-DD70/gallery-1.webp",
                    "/static/uploads/products/A4-DD70/gallery-2.webp",
                ],
            )
        )
    enriched.setdefault("approval_status", "APPROVED")
    return enriched
