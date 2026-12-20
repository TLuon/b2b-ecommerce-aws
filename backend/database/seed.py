"""Idempotent seed data loader matching v.docs/plan/07-seed-data.md.

Usage:
    python -m backend.database.seed
    python -m backend.database.seed --reset
"""

from __future__ import annotations

import argparse
import time
from typing import Any

from backend.database.client import BaseDatabaseClient, get_db
from backend.database.redis_client import CacheClient, get_cache
from backend.database.seed_person_a import VIETQR_CONFIG


def _build_platform_vouchers(now: int) -> list[dict[str, Any]]:
    valid_until = now + 30 * 86400
    return [
        {
            "pk": "VOUCHER#OFFICEHUB10",
            "sk": "RULE",
            "code": "OFFICEHUB10",
            "scope": "PLATFORM",
            "discount_type": "PERCENT",
            "discount_value": 10,
            "min_order_value": 5_000_000,
            "max_discount_cap": 500_000,
            "usage_limit": 100,
            "used_count": 0,
            "status": "ACTIVE",
            "valid_until": valid_until,
            "description": "Giảm 10% tối đa 500.000đ cho đơn từ 5.000.000đ",
        },
        {
            "pk": "VOUCHER#FREESHIP50",
            "sk": "RULE",
            "code": "FREESHIP50",
            "scope": "PLATFORM",
            "discount_type": "FIXED_AMOUNT",
            "discount_value": 50_000,
            "min_order_value": 1_000_000,
            "max_discount_cap": 50_000,
            "usage_limit": 200,
            "used_count": 0,
            "status": "ACTIVE",
            "valid_until": valid_until,
            "description": "Hỗ trợ phí vận chuyển 50.000đ cho đơn từ 1.000.000đ",
        },
    ]


def _build_shop_vouchers(now: int) -> list[dict[str, Any]]:
    valid_until = now + 30 * 86400
    return [
        {
            "pk": "SHOP#SHOP-ANPHAT",
            "sk": "VOUCHER#ANPHAT50K",
            "shop_id": "SHOP-ANPHAT",
            "code": "ANPHAT50K",
            "scope": "SHOP",
            "discount_type": "FIXED_AMOUNT",
            "discount_value": 50_000,
            "min_order_value": 1_500_000,
            "max_discount_cap": 50_000,
            "usage_limit": 100,
            "used_count": 0,
            "status": "ACTIVE",
            "valid_until": valid_until,
            "description": "Giảm 50.000đ đơn Shop An Phát từ 1.500.000đ",
        },
        {
            "pk": "SHOP#SHOP-MINHLONG",
            "sk": "VOUCHER#MINHLONG100K",
            "shop_id": "SHOP-MINHLONG",
            "code": "MINHLONG100K",
            "scope": "SHOP",
            "discount_type": "FIXED_AMOUNT",
            "discount_value": 100_000,
            "min_order_value": 3_000_000,
            "max_discount_cap": 100_000,
            "usage_limit": 100,
            "used_count": 0,
            "status": "ACTIVE",
            "valid_until": valid_until,
            "description": "Giảm 100.000đ đơn Shop Minh Long từ 3.000.000đ",
        },
        {
            "pk": "SHOP#SHOP-HOANGGIA",
            "sk": "VOUCHER#HOANGGIA5P",
            "shop_id": "SHOP-HOANGGIA",
            "code": "HOANGGIA5P",
            "scope": "SHOP",
            "discount_type": "PERCENT",
            "discount_value": 5,
            "min_order_value": 10_000_000,
            "max_discount_cap": 1_000_000,
            "usage_limit": 50,
            "used_count": 0,
            "status": "ACTIVE",
            "valid_until": valid_until,
            "description": "Giảm 5% tối đa 1.000.000đ đơn Shop Hoàng Gia từ 10.000.000đ",
        },
    ]


def _build_customer_wallets(now: int) -> list[dict[str, Any]]:
    return [
        {
            "pk": "COMP#COMP-001",
            "sk": "WALLET",
            "company_id": "COMP-001",
            "balance": 5_000_000,
            "reward_points": 1_500,
            "membership_tier": "GOLD",
            "tier_discount_pct": 1.5,
            "version": 1,
            "updated_at": now,
        },
        {
            "pk": "COMP#COMP-002",
            "sk": "WALLET",
            "company_id": "COMP-002",
            "balance": 1_200_000,
            "reward_points": 450,
            "membership_tier": "SILVER",
            "tier_discount_pct": 0.5,
            "version": 1,
            "updated_at": now,
        },
        {
            "pk": "COMP#COMP-003",
            "sk": "WALLET",
            "company_id": "COMP-003",
            "balance": 0,
            "reward_points": 0,
            "membership_tier": "STANDARD",
            "tier_discount_pct": 0.0,
            "version": 1,
            "updated_at": now,
        },
    ]


def _build_flash_sales(now: int) -> list[dict[str, Any]]:
    ends_at = now + 7200  # 2-hour golden window
    return [
        {
            "pk": "FLASH#FLASH-GOLD-01",
            "sk": "SKU#SHOP-MINHLONG#INK-CAN325",
            "campaign_id": "FLASH-GOLD-01",
            "title": "Flash Sale Giờ Vàng — Mực in Canon 325 chính hãng",
            "shop_id": "SHOP-MINHLONG",
            "sku_code": "INK-CAN325",
            "product_name": "Hộp mực in Canon 325",
            "original_price": 1_100_000,
            "flash_price": 890_000,
            "total_quota": 10,
            "remaining_qty": 10,
            "redis_quota_key": "flash:FLASH-GOLD-01:INK-CAN325",
            "starts_at": now - 600,
            "ends_at": ends_at,
            "status": "ACTIVE",
        },
        {
            "pk": "FLASH#FLASH-GOLD-02",
            "sk": "SKU#SHOP-ANPHAT#A4-DD70",
            "campaign_id": "FLASH-GOLD-02",
            "title": "Flash Sale Giờ Vàng — Giấy A4 Double A 70gsm",
            "shop_id": "SHOP-ANPHAT",
            "sku_code": "A4-DD70",
            "product_name": "Giấy A4 Double A 70gsm (5 ram/thùng)",
            "original_price": 330_000,
            "flash_price": 285_000,
            "total_quota": 50,
            "remaining_qty": 50,
            "redis_quota_key": "flash:FLASH-GOLD-02:A4-DD70",
            "starts_at": now - 600,
            "ends_at": ends_at,
            "status": "ACTIVE",
        },
    ]


def _build_tenders_and_bids(now: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    tenders = [
        {
            "pk": "TENDER#TND-2026-001",
            "sk": "META",
            "tender_id": "TND-2026-001",
            "creator_company_id": "COMP-001",
            "creator_company_name": "Công ty TNHH Phần mềm Sao Việt",
            "title": "Cung cấp 300 ghế công thái học Ergonomic cho dự án mở rộng văn phòng Q1",
            "category": "FURNITURE",
            "target_qty": 300,
            "max_budget": 800_000_000,
            "delivery_deadline": "2026-12-25",
            "deadline": now + 24 * 86400,
            "requirements": "Ghế lưới công thái học, có tựa đầu, bánh xe chống ồn, bảo hành tối thiểu 2 năm",
            "bids_count": 1,
            "status": "OPEN_BIDDING",
            "awarded_shop_id": None,
            "awarded_order_id": None,
            "version": 1,
            "created_at": now - 86400,
        }
    ]
    bids = [
        {
            "pk": "TENDER#TND-2026-001",
            "sk": "BID#SHOP-HOANGGIA",
            "bid_id": "BID-SHOP-HOANGGIA",
            "tender_id": "TND-2026-001",
            "shop_id": "SHOP-HOANGGIA",
            "shop_name": "Hoàng Gia Office & Safety",
            "bid_unit_price": 2_400_000,
            "total_bid_amount": 720_000_000,
            "warranty_months": 36,
            "delivery_days": 10,
            "note": "Shop Hoàng Gia cam kết hàng nhập khẩu chính hãng, bảo hành tận nơi 3 năm.",
            "status": "SUBMITTED",
            "created_at": now - 43200,
        }
    ]
    return tenders, bids


def _build_chat_messages() -> list[dict[str, Any]]:
    return [
        {
            "pk": "CONV#COMP-001#SHOP-ANPHAT",
            "sk": "MSG#2026-12-01T08:00:00Z",
            "conversation_id": "CONV#COMP-001#SHOP-ANPHAT",
            "company_id": "COMP-001",
            "shop_id": "SHOP-ANPHAT",
            "sender_id": "BUYER",
            "sender_name": "Công ty TNHH Phần mềm Sao Việt",
            "message_text": "Shop ơi, giấy Double A 70gsm đợt này thùng 5 ram bên mình còn sẵn 100 thùng không?",
            "attachment_url": None,
            "sku_ref": "A4-DD70",
            "is_read": True,
            "created_at": "2026-12-01T08:00:00Z",
        },
        {
            "pk": "CONV#COMP-001#SHOP-ANPHAT",
            "sk": "MSG#2026-12-01T08:02:00Z",
            "conversation_id": "CONV#COMP-001#SHOP-ANPHAT",
            "company_id": "COMP-001",
            "shop_id": "SHOP-ANPHAT",
            "sender_id": "SHOP",
            "sender_name": "An Phát Paper & Stationery",
            "message_text": "Dạ kho HCM hiện sẵn 500 thùng ạ, công ty mình đặt trong sáng nay thì bên em giao luôn trong chiều nhé!",
            "attachment_url": None,
            "sku_ref": "A4-DD70",
            "is_read": False,
            "created_at": "2026-12-01T08:02:00Z",
        },
    ]


def _build_reviews_and_tickets(now: int) -> list[dict[str, Any]]:
    return [
        {
            "pk": "REVIEW#A4-DD70",
            "sk": "COMP#COMP-001#O-20261129-0001",
            "record_type": "PRODUCT_REVIEW",
            "sku_code": "A4-DD70",
            "shop_id": "SHOP-ANPHAT",
            "order_id": "O-20261129-0001",
            "company_id": "COMP-001",
            "rating": 5,
            "comment": "Giấy Double A dày dặn, in 2 mặt không hề bị kẹt giấy, shop An Phát giao hàng rất nhanh.",
            "created_at": now - 86400,
        },
        {
            "pk": "REVIEW#CHAIR-ERGO",
            "sk": "COMP#COMP-002#O-20261129-0002",
            "record_type": "PRODUCT_REVIEW",
            "sku_code": "CHAIR-ERGO",
            "shop_id": "SHOP-HOANGGIA",
            "order_id": "O-20261129-0002",
            "company_id": "COMP-002",
            "rating": 5,
            "comment": "Ghế ngồi êm, tựa lưng đỡ cột sống tốt, lắp ráp tiện lợi.",
            "created_at": now - 72000,
        },
        {
            "pk": "TICKET#TCK-2026-0001",
            "sk": "META",
            "record_type": "SUPPORT_TICKET",
            "ticket_id": "TCK-2026-0001",
            "order_id": "O-20261129-0001",
            "shop_id": "SHOP-HOANGGIA",
            "company_id": "COMP-001",
            "type": "DISPUTE_COMPLAINT",
            "description": "Giao thiếu 2 cái kẹp bướm và 1 hộp găng tay bị rách vỏ hộp.",
            "evidence_image_url": "https://s3.ap-southeast-1.amazonaws.com/officehub-pod/DISPUTE-O1001-HG.jpg",
            "requested_refund_amount": 500_000,
            "approved_refund_amount": 0,
            "shop_response": "Sẵn sàng gửi bù hoặc hoàn tiền hỗ trợ ngay trong ngày hôm nay.",
            "admin_note": None,
            "status": "OPEN",
            "version": 1,
            "created_at": now - 36000,
        },
    ]


def _build_reference_companies() -> list[dict[str, Any]]:
    return [
        {
            "pk": "COMP#COMP-001",
            "sk": "PROFILE",
            "company_id": "COMP-001",
            "company_name": "Công ty TNHH Phần mềm Sao Việt",
            "tax_code": "0312345678",
            "kyb_status": "VERIFIED",
            "credit_limit": 200_000_000,
            "locked_credit": 0,
            "used_credit": 0,
            "payment_terms": "NET_30",
            "version": 1,
        },
        {
            "pk": "COMP#COMP-002",
            "sk": "PROFILE",
            "company_id": "COMP-002",
            "company_name": "Công ty CP Xây dựng Bình Minh",
            "tax_code": "0398765432",
            "kyb_status": "VERIFIED",
            "credit_limit": 0,
            "locked_credit": 0,
            "used_credit": 0,
            "payment_terms": "VIETQR",
            "version": 1,
        },
        {
            "pk": "COMP#COMP-003",
            "sk": "PROFILE",
            "company_id": "COMP-003",
            "company_name": "Công ty Thương mại Tân Phát",
            "tax_code": "0311122233",
            "kyb_status": "PENDING_KYB",
            "credit_limit": 0,
            "locked_credit": 0,
            "used_credit": 0,
            "payment_terms": "VIETQR",
            "version": 1,
        },
    ]


def _build_reference_shops() -> list[dict[str, Any]]:
    return [
        {
            "pk": "SHOP#SHOP-ANPHAT",
            "sk": "PROFILE",
            "shop_id": "SHOP-ANPHAT",
            "shop_name": "An Phát Paper & Stationery",
            "tax_code": "0300000001",
            "commission_rate": 0.05,
            "status": "ACTIVE",
            "warehouses": ["WH-HCM"],
            "category": "STATIONERY",
        },
        {
            "pk": "SHOP#SHOP-MINHLONG",
            "sk": "PROFILE",
            "shop_id": "SHOP-MINHLONG",
            "shop_name": "Minh Long Printing Supplies",
            "tax_code": "0300000002",
            "commission_rate": 0.05,
            "status": "ACTIVE",
            "warehouses": ["WH-HCM"],
            "category": "PRINTING",
        },
        {
            "pk": "SHOP#SHOP-HOANGGIA",
            "sk": "PROFILE",
            "shop_id": "SHOP-HOANGGIA",
            "shop_name": "Hoàng Gia Office & Safety",
            "tax_code": "0300000003",
            "commission_rate": 0.06,
            "status": "ACTIVE",
            "warehouses": ["WH-HCM", "WH-HN"],
            "category": "FURNITURE_SAFETY",
        },
        {
            "pk": "SHOP#SHOP-TEST-SUSPENDED",
            "sk": "PROFILE",
            "shop_id": "SHOP-TEST-SUSPENDED",
            "shop_name": "Shop Kiểm Thử Đình Chỉ",
            "tax_code": "0300000099",
            "commission_rate": 0.05,
            "status": "SUSPENDED",
            "warehouses": ["WH-HCM"],
            "category": "STATIONERY",
        },
    ]


def _build_reference_products() -> list[dict[str, Any]]:
    return [
        {
            "pk": "PROD#A4-DD70",
            "sk": "SKU#A4-DD70",
            "sku_code": "A4-DD70",
            "shop_id": "SHOP-ANPHAT",
            "category_id": "STATIONERY",
            "name": "Giấy A4 Double A 70gsm (5 ram/thùng)",
            "unit": "Thùng",
            "moq": 5,
            "order_increment": 1,
            "base_price": 330_000,
            "vat_rate": 0.10,
            "stock_qty": 500,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": 49, "discount_pct": 5, "unit_price": 313_500},
                {"min_qty": 50, "max_qty": 199, "discount_pct": 12, "unit_price": 290_400},
                {"min_qty": 200, "max_qty": None, "discount_pct": 18, "unit_price": 270_600},
            ],
        },
        {
            "pk": "PROD#PEN-TL027",
            "sk": "SKU#PEN-TL027",
            "sku_code": "PEN-TL027",
            "shop_id": "SHOP-ANPHAT",
            "category_id": "STATIONERY",
            "name": "Bút bi Thiên Long TL-027 (20 cây/hộp)",
            "unit": "Hộp",
            "moq": 10,
            "order_increment": 1,
            "base_price": 48_000,
            "vat_rate": 0.10,
            "stock_qty": 1_000,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": 49, "discount_pct": 5, "unit_price": 45_600},
                {"min_qty": 50, "max_qty": None, "discount_pct": 10, "unit_price": 43_200},
            ],
        },
        {
            "pk": "PROD#FILE-BIA7",
            "sk": "SKU#FILE-BIA7",
            "sku_code": "FILE-BIA7",
            "shop_id": "SHOP-ANPHAT",
            "category_id": "STATIONERY",
            "name": "Bìa còng 7cm chuyên dụng",
            "unit": "Cái",
            "moq": 20,
            "order_increment": 10,
            "base_price": 32_000,
            "vat_rate": 0.10,
            "stock_qty": 800,
            "tiered_prices": [
                {"min_qty": 20, "max_qty": 99, "discount_pct": 5, "unit_price": 30_400},
                {"min_qty": 100, "max_qty": None, "discount_pct": 10, "unit_price": 28_800},
            ],
        },
        {
            "pk": "PROD#CLIP-32",
            "sk": "SKU#CLIP-32",
            "sku_code": "CLIP-32",
            "shop_id": "SHOP-ANPHAT",
            "category_id": "STATIONERY",
            "name": "Kẹp bướm 32mm (12 cái/hộp)",
            "unit": "Hộp",
            "moq": 12,
            "order_increment": 1,
            "base_price": 28_000,
            "vat_rate": 0.10,
            "stock_qty": 600,
            "tiered_prices": [
                {"min_qty": 50, "max_qty": None, "discount_pct": 5, "unit_price": 26_600},
            ],
        },
        {
            "pk": "PROD#TONER-HP78A",
            "sk": "SKU#TONER-HP78A",
            "sku_code": "TONER-HP78A",
            "shop_id": "SHOP-MINHLONG",
            "category_id": "PRINTING",
            "name": "Hộp mực in HP 78A chính hãng",
            "unit": "Hộp",
            "moq": 2,
            "order_increment": 1,
            "base_price": 1_250_000,
            "vat_rate": 0.10,
            "stock_qty": 5,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": None, "discount_pct": 3, "unit_price": 1_212_500},
            ],
        },
        {
            "pk": "PROD#INK-CAN325",
            "sk": "SKU#INK-CAN325",
            "sku_code": "INK-CAN325",
            "shop_id": "SHOP-MINHLONG",
            "category_id": "PRINTING",
            "name": "Hộp mực in Canon 325",
            "unit": "Hộp",
            "moq": 2,
            "order_increment": 1,
            "base_price": 1_100_000,
            "vat_rate": 0.10,
            "stock_qty": 30,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": None, "discount_pct": 3, "unit_price": 1_067_000},
            ],
        },
        {
            "pk": "PROD#PRN-HP404DN",
            "sk": "SKU#PRN-HP404DN",
            "sku_code": "PRN-HP404DN",
            "shop_id": "SHOP-MINHLONG",
            "category_id": "PRINTING",
            "name": "Máy in HP LaserJet Pro M404dn",
            "unit": "Cái",
            "moq": 1,
            "order_increment": 1,
            "base_price": 9_800_000,
            "vat_rate": 0.10,
            "stock_qty": 15,
            "tiered_prices": [],
        },
        {
            "pk": "PROD#CHAIR-ERGO",
            "sk": "SKU#CHAIR-ERGO",
            "sku_code": "CHAIR-ERGO",
            "shop_id": "SHOP-HOANGGIA",
            "category_id": "FURNITURE",
            "name": "Ghế công thái học Ergonomic X1",
            "unit": "Cái",
            "moq": 3,
            "order_increment": 1,
            "base_price": 2_900_000,
            "vat_rate": 0.10,
            "stock_qty": 60,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": None, "discount_pct": 4, "unit_price": 2_784_000},
            ],
        },
        {
            "pk": "PROD#HELMET-SAFE",
            "sk": "SKU#HELMET-SAFE",
            "sku_code": "HELMET-SAFE",
            "shop_id": "SHOP-HOANGGIA",
            "category_id": "SAFETY",
            "name": "Mũ bảo hộ lao động tiêu chuẩn",
            "unit": "Cái",
            "moq": 20,
            "order_increment": 10,
            "base_price": 85_000,
            "vat_rate": 0.10,
            "stock_qty": 400,
            "tiered_prices": [
                {"min_qty": 20, "max_qty": 99, "discount_pct": 5, "unit_price": 80_750},
                {"min_qty": 100, "max_qty": None, "discount_pct": 10, "unit_price": 76_500},
            ],
        },
        {
            "pk": "PROD#GLOVE-PU",
            "sk": "SKU#GLOVE-PU",
            "sku_code": "GLOVE-PU",
            "shop_id": "SHOP-HOANGGIA",
            "category_id": "SAFETY",
            "name": "Găng tay phủ PU (12 đôi/hộp)",
            "unit": "Hộp",
            "moq": 5,
            "order_increment": 1,
            "base_price": 190_000,
            "vat_rate": 0.10,
            "stock_qty": 200,
            "tiered_prices": [
                {"min_qty": 20, "max_qty": None, "discount_pct": 5, "unit_price": 180_500},
            ],
        },
    ]


def _build_cross_shop_bundles() -> list[dict[str, Any]]:
    return [
        {
            "pk": "CONFIG#BUNDLES",
            "sk": "BUNDLE#COMBO-PRINT-SETUP",
            "bundle_id": "COMBO-PRINT-SETUP",
            "name": "Trọn bộ giải pháp in ấn văn phòng",
            "shops": ["SHOP-MINHLONG", "SHOP-ANPHAT"],
            "items": [
                {"sku_code": "PRN-HP404DN", "shop_id": "SHOP-MINHLONG", "qty": 1},
                {"sku_code": "TONER-HP78A", "shop_id": "SHOP-MINHLONG", "qty": 2},
                {"sku_code": "A4-DD70", "shop_id": "SHOP-ANPHAT", "qty": 5},
            ],
            "benefit": "Giảm thêm 3% tổng tiền hàng",
        },
        {
            "pk": "CONFIG#BUNDLES",
            "sk": "BUNDLE#COMBO-NEW-STAFF",
            "bundle_id": "COMBO-NEW-STAFF",
            "name": "Gói trang bị chỗ ngồi làm việc",
            "shops": ["SHOP-HOANGGIA", "SHOP-ANPHAT"],
            # Quantities aligned to each SKU's MOQ (3, 10, 20) so 1-click add-to-cart passes FR-21 validation
            "items": [
                {"sku_code": "CHAIR-ERGO", "shop_id": "SHOP-HOANGGIA", "qty": 3},
                {"sku_code": "PEN-TL027", "shop_id": "SHOP-ANPHAT", "qty": 10},
                {"sku_code": "FILE-BIA7", "shop_id": "SHOP-ANPHAT", "qty": 20},
            ],
            "benefit": "Tặng kèm hộp kẹp bướm CLIP-32",
        },
        {
            "pk": "CONFIG#BUNDLES",
            "sk": "BUNDLE#COMBO-WAREHOUSE",
            "bundle_id": "COMBO-WAREHOUSE",
            "name": "Gói an toàn kho vận",
            "shops": ["SHOP-HOANGGIA"],
            "items": [
                {"sku_code": "HELMET-SAFE", "shop_id": "SHOP-HOANGGIA", "qty": 20},
                {"sku_code": "GLOVE-PU", "shop_id": "SHOP-HOANGGIA", "qty": 5},
            ],
            "benefit": "Chiết khấu 5%",
        },
    ]


def _build_reference_orders_and_settlements(now: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    orders = [
        {
            "pk": "ORDER#O-20261129-0001",
            "sk": "META",
            "order_id": "O-20261129-0001",
            "company_id": "COMP-001",
            "shop_ids": ["SHOP-ANPHAT", "SHOP-MINHLONG", "SHOP-HOANGGIA"],
            "total_amount": 31_486_400,
            "payment_method": "NET_30",
            "order_status": "DELIVERED",
            "pod_image_url": "https://s3.ap-southeast-1.amazonaws.com/officehub-pod/POD-O1001-HG.jpg",
            "created_at": now - 172800,
        }
    ]
    settlements = [
        {
            "pk": "SHOP#SHOP-ANPHAT",
            "sk": "SETTLE#O-20261129-0001",
            "settlement_id": "SETTLE-AP-O-20261129-0001",
            "shop_id": "SHOP-ANPHAT",
            "order_id": "O-20261129-0001",
            "gross_amount": 17_424_000,
            "commission_rate": 0.05,
            "commission_amount": 871_200,
            "dispute_deduction": 0,
            "net_payout": 16_552_800,
            "status": "READY",
            "version": 1,
            "updated_at": now - 86400,
        },
        {
            "pk": "SHOP#SHOP-HOANGGIA",
            "sk": "SETTLE#O-20261129-0001",
            "settlement_id": "SETTLE-HG-O-20261129-0001",
            "shop_id": "SHOP-HOANGGIA",
            "order_id": "O-20261129-0001",
            "gross_amount": 8_700_000,
            "commission_rate": 0.06,
            "commission_amount": 522_000,
            "dispute_deduction": 0,
            "net_payout": 8_178_000,
            "status": "READY",
            "version": 1,
            "updated_at": now - 86400,
        },
    ]
    return orders, settlements


def _build_parquet_orders_history() -> list[dict[str, Any]]:
    return [
        {
            "order_id": "O-20261105-0001",
            "shop_id": "SHOP-ANPHAT",
            "company_id": "COMP-001",
            "total_amount": 64_200_000,
            "commission_amount": 3_210_000,
            "created_date": "2026-11-05",
            "status": "DELIVERED",
        },
        {
            "order_id": "O-20261112-0002",
            "shop_id": "SHOP-ANPHAT",
            "company_id": "COMP-002",
            "total_amount": 118_200_000,
            "commission_amount": 5_910_000,
            "created_date": "2026-11-12",
            "status": "DELIVERED",
        },
        {
            "order_id": "O-20261115-0003",
            "shop_id": "SHOP-MINHLONG",
            "company_id": "COMP-001",
            "total_amount": 95_600_000,
            "commission_amount": 4_780_000,
            "created_date": "2026-11-15",
            "status": "DELIVERED",
        },
        {
            "order_id": "O-20261121-0004",
            "shop_id": "SHOP-MINHLONG",
            "company_id": "COMP-002",
            "total_amount": 120_000_000,
            "commission_amount": 6_000_000,
            "created_date": "2026-11-21",
            "status": "DELIVERED",
        },
        {
            "order_id": "O-20261124-0005",
            "shop_id": "SHOP-HOANGGIA",
            "company_id": "COMP-001",
            "total_amount": 185_400_000,
            "commission_amount": 11_124_000,
            "created_date": "2026-11-24",
            "status": "DELIVERED",
        },
        {
            "order_id": "O-20261129-0006",
            "shop_id": "SHOP-HOANGGIA",
            "company_id": "COMP-002",
            "total_amount": 155_500_000,
            "commission_amount": 9_330_000,
            "created_date": "2026-11-29",
            "status": "DELIVERED",
        },
    ]


def seed_all(
    legacy_db: Any = None,
    *,
    reset: bool = False,
    db: BaseDatabaseClient | None = None,
    cache: CacheClient | None = None,
) -> dict[str, int]:
    """Seed all Person B tables (or Person A InMemoryDynamoStore when passed positionally)."""
    if legacy_db is not None and not isinstance(legacy_db, BaseDatabaseClient):
        from backend.database.seed_person_a import seed_all as seed_person_a_all

        return seed_person_a_all(legacy_db, reset=reset)

    client = db or legacy_db or get_db()
    cache_client = cache or get_cache()
    now = int(time.time())

    if reset:
        client.clear_all()
        cache_client.clear_memory()

    counts: dict[str, int] = {}

    def _put_many(table_name: str, items: list[dict[str, Any]]) -> None:
        for item in items:
            client.put_item(table_name, item)
        counts[table_name] = len(items)

    # Person B tables
    _put_many("Platform_Vouchers", _build_platform_vouchers(now))
    _put_many("Shop_Vouchers", _build_shop_vouchers(now))
    _put_many("Customer_Wallets", _build_customer_wallets(now))

    flash_sales = _build_flash_sales(now)
    _put_many("Flash_Sale_Campaigns", flash_sales)
    for fs in flash_sales:
        cache_client.set_quota(fs["redis_quota_key"], fs["remaining_qty"], ttl_seconds=86400)

    tenders, bids = _build_tenders_and_bids(now)
    _put_many("B2B_Tenders", tenders)
    _put_many("Tender_Bids", bids)
    _put_many("Chat_Messages", _build_chat_messages())
    _put_many("Support_Tickets", _build_reviews_and_tickets(now))

    from backend.database.media_seed import enrich_product_media, enrich_shop_media

    # Reference tables for standalone local development
    _put_many("B2B_Companies", _build_reference_companies())
    _put_many("Shops", [enrich_shop_media(s) for s in _build_reference_shops()])
    _put_many("Products_Catalog", [enrich_product_media(p) for p in _build_reference_products()])

    orders, settlements = _build_reference_orders_and_settlements(now)
    _put_many("B2B_Orders", orders)
    _put_many("Shop_Settlements", settlements)

    system_configs = _build_cross_shop_bundles() + [
        {
            "pk": "CONFIG#CHAOS",
            "sk": "FAULT_INJECT",
            "mode": "NONE",
            "updated_by": "seed",
            "updated_at": now,
        }
    ]
    _put_many("System_Config", system_configs)

    # Local Athena SQL analytical table
    parquet_rows = _build_parquet_orders_history()
    for row in parquet_rows:
        client.upsert_parquet_order(row)
    counts["parquet_orders"] = len(parquet_rows)

    if db is None:
        from backend.database.seed_person_a import seed_all as seed_person_a_all

        seed_person_a_all(reset=False)

    return counts


def seed_if_empty(
    *,
    db: BaseDatabaseClient | None = None,
    cache: CacheClient | None = None,
) -> dict[str, int] | None:
    """Seed only when Platform_Vouchers is empty (used on FastAPI startup)."""
    client = db or get_db()
    if client.count_items("Platform_Vouchers") == 0:
        return seed_all(reset=False, db=db, cache=cache)
    if db is None and client.count_items("B2B_Users") == 0:
        from backend.database.seed_person_a import seed_all as seed_person_a_all

        seed_person_a_all(reset=False)
    # Still make sure Redis/in-memory Flash Sale quotas are warmed up on restart
    cache_client = cache or get_cache()
    for fs in client.scan("Flash_Sale_Campaigns"):
        key = fs.get("redis_quota_key")
        if key and cache_client.get_quota(key) is None:
            cache_client.set_quota(key, int(fs.get("remaining_qty", 0)), ttl_seconds=86400)
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed OfficeHub B2B Person B data")
    parser.add_argument("--reset", action="store_true", help="Clear local DB before seeding")
    args = parser.parse_args()
    summary = seed_all(reset=args.reset)
    print("Seed completed successfully:")
    for tbl, cnt in summary.items():
        print(f"  - {tbl}: {cnt} records")


if __name__ == "__main__":
    main()
