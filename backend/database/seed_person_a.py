"""
Seed Data script for Person A (Core Marketplace & Cloud Transactions).
Populates the 12 core DynamoDB tables according to v.docs/plan/07-seed-data.md:
- 3 Active Shops + 1 Suspended Test Shop
- 10 Main SKUs (+ 1 Suspended Shop SKU for FR-11 verification)
- Inventory Stock (with TONER-HP78A = 5 for Concurrency Test Scenario 4)
- 3 Buyer Companies (VERIFIED Net-30, VERIFIED VietQR-only, PENDING_KYB) + PLATFORM
- 11 Users across all RBAC roles
- Sample Contract Price (Priority Tier 2) & RFQ Quote (Priority Tier 1)
"""

from __future__ import annotations

import time
from typing import Dict

from backend.common.db import LocalDynamoDBStore, get_db
from backend.common.security import hash_password

_DEFAULT_DEMO_PASSWORD_HASH = hash_password("123456")

VIETQR_CONFIG = {
    "bankId": "vietcombank",
    "bankName": "Ngân hàng TMCP Ngoại thương Việt Nam (Vietcombank)",
    "accountNo": "9344566957",
    "accountName": "TRAN THANH LUON",
    "template": "compact2",
    "qrEndpoint": "https://img.vietqr.io/image",
}


def _merge_put(store: LocalDynamoDBStore, table: str, item: Dict) -> None:
    existing = store.get_item(table, {"pk": item["pk"], "sk": item["sk"]}) or {}
    merged = {**existing, **item}
    if table == "Shops" and "shop_name" not in merged and "name" in merged:
        merged["shop_name"] = merged["name"]
    if table == "B2B_Companies" and "company_name" not in merged and "name" in merged:
        merged["company_name"] = merged["name"]
    store.put_item(table, merged)


def seed_all(db: LocalDynamoDBStore | None = None, reset: bool = True) -> Dict[str, int]:
    """Populate Person A's core tables with deterministic seed data."""
    store = db or get_db()
    if reset:
        from backend.api.flash_sales import invalidate_products_cache
        from backend.common.runtime_state import reset_fault_injection

        store.clear()
        reset_fault_injection()
        invalidate_products_cache()

    now = int(time.time())

    # 1. Shops (3 active shops + 1 suspended shop for FR-11)
    shops = [
        {
            "pk": "SHOP#SHOP-ANPHAT",
            "sk": "PROFILE",
            "shop_id": "SHOP-ANPHAT",
            "name": "An Phát Paper & Stationery",
            "tax_code": "0300000001",
            "commission_rate": 0.05,
            "status": "ACTIVE",
            "warehouses": ["WH-HCM"],
            "category": "Văn phòng phẩm",
            "description": "Chuyên giấy in Double A, bút viết, bìa hồ sơ và vật tư văn phòng.",
            "created_at": now,
        },
        {
            "pk": "SHOP#SHOP-MINHLONG",
            "sk": "PROFILE",
            "shop_id": "SHOP-MINHLONG",
            "name": "Minh Long Printing Supplies",
            "tax_code": "0300000002",
            "commission_rate": 0.05,
            "status": "ACTIVE",
            "warehouses": ["WH-HCM"],
            "category": "In ấn & Máy móc",
            "description": "Thiết bị máy in LaserJet, hộp mực HP & Canon chính hãng.",
            "created_at": now,
        },
        {
            "pk": "SHOP#SHOP-HOANGGIA",
            "sk": "PROFILE",
            "shop_id": "SHOP-HOANGGIA",
            "name": "Hoàng Gia Office & Safety",
            "tax_code": "0300000003",
            "commission_rate": 0.06,
            "status": "ACTIVE",
            "warehouses": ["WH-HCM", "WH-HN"],
            "category": "Nội thất & Bảo hộ",
            "description": "Ghế công thái học Ergonomic và trang thiết bị bảo hộ lao động.",
            "created_at": now,
        },
        {
            "pk": "SHOP#SHOP-TEST-SUSPENDED",
            "sk": "PROFILE",
            "shop_id": "SHOP-TEST-SUSPENDED",
            "name": "Cửa hàng Tạm Ngưng (Test FR-11)",
            "tax_code": "0300000099",
            "commission_rate": 0.05,
            "status": "SUSPENDED",
            "warehouses": ["WH-HCM"],
            "category": "Kiểm thử",
            "description": "Shop trạng thái SUSPENDED dùng để kiểm thử ẩn SKU và chặn giỏ hàng.",
            "created_at": now,
        },
    ]
    from backend.database.media_seed import enrich_product_media, enrich_shop_media

    for shop in shops:
        _merge_put(store, "Shops", enrich_shop_media(shop))

    # 2. Products_Catalog (10 main SKUs + 1 suspended SKU)
    products = [
        # SHOP-ANPHAT
        {
            "pk": "PROD#A4-DD70",
            "sk": "SKU#A4-DD70",
            "product_id": "A4-DD70",
            "sku_code": "A4-DD70",
            "shop_id": "SHOP-ANPHAT",
            "category_id": "STATIONERY",
            "name": "Giấy A4 Double A 70gsm (5 ram/thùng)",
            "unit": "Thùng",
            "moq": 5,
            "order_increment": 1,
            "base_price": 330000,
            "vat_rate": 0.10,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": 49, "discount_pct": 5, "unit_price": 313500},
                {"min_qty": 50, "max_qty": 199, "discount_pct": 12, "unit_price": 290400},
                {"min_qty": 200, "max_qty": None, "discount_pct": 18, "unit_price": 270600},
            ],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        {
            "pk": "PROD#PEN-TL027",
            "sk": "SKU#PEN-TL027",
            "product_id": "PEN-TL027",
            "sku_code": "PEN-TL027",
            "shop_id": "SHOP-ANPHAT",
            "category_id": "STATIONERY",
            "name": "Bút bi Thiên Long TL-027 (20 cây/hộp)",
            "unit": "Hộp",
            "moq": 10,
            "order_increment": 1,
            "base_price": 48000,
            "vat_rate": 0.10,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": 49, "discount_pct": 5, "unit_price": 45600},
                {"min_qty": 50, "max_qty": None, "discount_pct": 10, "unit_price": 43200},
            ],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        {
            "pk": "PROD#FILE-BIA7",
            "sk": "SKU#FILE-BIA7",
            "product_id": "FILE-BIA7",
            "sku_code": "FILE-BIA7",
            "shop_id": "SHOP-ANPHAT",
            "category_id": "STATIONERY",
            "name": "Bìa còng 7cm chuyên dụng",
            "unit": "Cái",
            "moq": 20,
            "order_increment": 10,
            "base_price": 32000,
            "vat_rate": 0.10,
            "tiered_prices": [
                {"min_qty": 20, "max_qty": 99, "discount_pct": 5, "unit_price": 30400},
                {"min_qty": 100, "max_qty": None, "discount_pct": 10, "unit_price": 28800},
            ],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        {
            "pk": "PROD#CLIP-32",
            "sk": "SKU#CLIP-32",
            "product_id": "CLIP-32",
            "sku_code": "CLIP-32",
            "shop_id": "SHOP-ANPHAT",
            "category_id": "STATIONERY",
            "name": "Kẹp bướm 32mm (12 cái/hộp)",
            "unit": "Hộp",
            "moq": 12,
            "order_increment": 1,
            "base_price": 28000,
            "vat_rate": 0.10,
            "tiered_prices": [
                {"min_qty": 50, "max_qty": None, "discount_pct": 5, "unit_price": 26600},
            ],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        # SHOP-MINHLONG
        {
            "pk": "PROD#TONER-HP78A",
            "sk": "SKU#TONER-HP78A",
            "product_id": "TONER-HP78A",
            "sku_code": "TONER-HP78A",
            "shop_id": "SHOP-MINHLONG",
            "category_id": "PRINTING",
            "name": "Hộp mực in HP 78A chính hãng",
            "unit": "Hộp",
            "moq": 2,
            "order_increment": 1,
            "base_price": 1250000,
            "vat_rate": 0.10,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": None, "discount_pct": 3, "unit_price": 1212500},
            ],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        {
            "pk": "PROD#INK-CAN325",
            "sk": "SKU#INK-CAN325",
            "product_id": "INK-CAN325",
            "sku_code": "INK-CAN325",
            "shop_id": "SHOP-MINHLONG",
            "category_id": "PRINTING",
            "name": "Hộp mực in Canon 325",
            "unit": "Hộp",
            "moq": 2,
            "order_increment": 1,
            "base_price": 1100000,
            "vat_rate": 0.10,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": None, "discount_pct": 3, "unit_price": 1067000},
            ],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        {
            "pk": "PROD#PRN-HP404DN",
            "sk": "SKU#PRN-HP404DN",
            "product_id": "PRN-HP404DN",
            "sku_code": "PRN-HP404DN",
            "shop_id": "SHOP-MINHLONG",
            "category_id": "PRINTING",
            "name": "Máy in HP LaserJet Pro M404dn",
            "unit": "Cái",
            "moq": 1,
            "order_increment": 1,
            "base_price": 9800000,
            "vat_rate": 0.10,
            "tiered_prices": [],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        # SHOP-HOANGGIA
        {
            "pk": "PROD#CHAIR-ERGO",
            "sk": "SKU#CHAIR-ERGO",
            "product_id": "CHAIR-ERGO",
            "sku_code": "CHAIR-ERGO",
            "shop_id": "SHOP-HOANGGIA",
            "category_id": "FURNITURE_SAFETY",
            "name": "Ghế công thái học Ergonomic X1",
            "unit": "Cái",
            "moq": 3,
            "order_increment": 1,
            "base_price": 2900000,
            "vat_rate": 0.10,
            "tiered_prices": [
                {"min_qty": 10, "max_qty": None, "discount_pct": 4, "unit_price": 2784000},
            ],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        {
            "pk": "PROD#HELMET-SAFE",
            "sk": "SKU#HELMET-SAFE",
            "product_id": "HELMET-SAFE",
            "sku_code": "HELMET-SAFE",
            "shop_id": "SHOP-HOANGGIA",
            "category_id": "FURNITURE_SAFETY",
            "name": "Mũ bảo hộ lao động tiêu chuẩn",
            "unit": "Cái",
            "moq": 20,
            "order_increment": 10,
            "base_price": 85000,
            "vat_rate": 0.10,
            "tiered_prices": [
                {"min_qty": 20, "max_qty": 99, "discount_pct": 5, "unit_price": 80750},
                {"min_qty": 100, "max_qty": None, "discount_pct": 10, "unit_price": 76500},
            ],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        {
            "pk": "PROD#GLOVE-PU",
            "sk": "SKU#GLOVE-PU",
            "product_id": "GLOVE-PU",
            "sku_code": "GLOVE-PU",
            "shop_id": "SHOP-HOANGGIA",
            "category_id": "FURNITURE_SAFETY",
            "name": "Găng tay phủ PU (12 đôi/hộp)",
            "unit": "Hộp",
            "moq": 5,
            "order_increment": 1,
            "base_price": 190000,
            "vat_rate": 0.10,
            "tiered_prices": [
                {"min_qty": 20, "max_qty": None, "discount_pct": 5, "unit_price": 180500},
            ],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
        # Suspended shop product (for FR-11 test)
        {
            "pk": "PROD#SUSP-ITEM",
            "sk": "SKU#SUSP-ITEM",
            "product_id": "SUSP-ITEM",
            "sku_code": "SUSP-ITEM",
            "shop_id": "SHOP-TEST-SUSPENDED",
            "category_id": "STATIONERY",
            "name": "Sản phẩm thuộc Shop Tạm Ngưng",
            "unit": "Cái",
            "moq": 1,
            "order_increment": 1,
            "base_price": 100000,
            "vat_rate": 0.10,
            "tiered_prices": [],
            "default_warehouse": "WH-HCM",
            "status": "ACTIVE",
        },
    ]
    for prod in products:
        _merge_put(store, "Products_Catalog", enrich_product_media(prod))

    # 3. Inventory_Stock (Optimistic Locking `version` starts at 1)
    inventory_rows = [
        ("SHOP-ANPHAT", "A4-DD70", "WH-HCM", 500),
        ("SHOP-ANPHAT", "PEN-TL027", "WH-HCM", 1000),
        ("SHOP-ANPHAT", "FILE-BIA7", "WH-HCM", 800),
        ("SHOP-ANPHAT", "CLIP-32", "WH-HCM", 600),
        # TONER-HP78A intentionally has 5 units for Concurrency Scenario 4
        ("SHOP-MINHLONG", "TONER-HP78A", "WH-HCM", 5),
        ("SHOP-MINHLONG", "INK-CAN325", "WH-HCM", 30),
        ("SHOP-MINHLONG", "PRN-HP404DN", "WH-HCM", 15),
        ("SHOP-HOANGGIA", "CHAIR-ERGO", "WH-HCM", 60),
        ("SHOP-HOANGGIA", "CHAIR-ERGO", "WH-HN", 25),
        ("SHOP-HOANGGIA", "HELMET-SAFE", "WH-HCM", 400),
        ("SHOP-HOANGGIA", "GLOVE-PU", "WH-HCM", 200),
        ("SHOP-TEST-SUSPENDED", "SUSP-ITEM", "WH-HCM", 50),
    ]
    for shop_id, sku_code, wh_id, qty in inventory_rows:
        store.put_item(
            "Inventory_Stock",
            {
                "pk": f"SKU#{shop_id}#{sku_code}",
                "sk": f"WAREHOUSE#{wh_id}",
                "shop_id": shop_id,
                "sku_code": sku_code,
                "warehouse_id": wh_id,
                "available_qty": qty,
                "locked_qty": 0,
                "version": 1,
                "updated_at": now,
            },
        )

    # 4. B2B_Companies
    companies = [
        {
            "pk": "COMP#COMP-001",
            "sk": "PROFILE",
            "company_id": "COMP-001",
            "name": "Công ty TNHH Phần mềm Sao Việt",
            "tax_code": "0312345678",
            "kyb_status": "VERIFIED",
            "credit_limit": 200000000,
            "locked_credit": 0,
            "used_credit": 0,
            "version": 1,
            "address": "Tầng 12, Tòa nhà E-Town, Tân Bình, TP.HCM",
            "created_at": now,
        },
        {
            "pk": "COMP#COMP-002",
            "sk": "PROFILE",
            "company_id": "COMP-002",
            "name": "Công ty CP Xây dựng Bình Minh",
            "tax_code": "0398765432",
            "kyb_status": "VERIFIED",
            "credit_limit": 0,
            "locked_credit": 0,
            "used_credit": 0,
            "version": 1,
            "address": "Số 45 Nguyễn Hữu Cảnh, Bình Thạnh, TP.HCM",
            "created_at": now,
        },
        {
            "pk": "COMP#COMP-003",
            "sk": "PROFILE",
            "company_id": "COMP-003",
            "name": "Công ty Thương mại Tân Phát",
            "tax_code": "0311122233",
            "kyb_status": "PENDING_KYB",
            "credit_limit": 0,
            "locked_credit": 0,
            "used_credit": 0,
            "version": 1,
            "address": "Số 18 Hoàng Hoa Thám, Hà Nội",
            "created_at": now,
        },
        {
            "pk": "COMP#PLATFORM",
            "sk": "PROFILE",
            "company_id": "PLATFORM",
            "name": "Sàn OfficeHub B2B Enterprise",
            "tax_code": "0399999999",
            "kyb_status": "VERIFIED",
            "credit_limit": 0,
            "locked_credit": 0,
            "used_credit": 0,
            "version": 1,
            "address": "Quận 1, TP.HCM",
            "created_at": now,
        },
    ]
    for comp in companies:
        _merge_put(store, "B2B_Companies", comp)

    # 5. B2B_Users (with email + password_hash for real Auth in Phase B1.2)
    users = [
        ("COMP-001", "u-sv-req", "muahang@saoviet.vn", "Nguyễn Văn Mua (Sao Việt)", "REQUESTER", 5000000, None),
        ("COMP-001", "u-sv-appr", "duyet@saoviet.vn", "Trần Thị Duyệt (Sao Việt)", "APPROVER", None, None),
        ("COMP-001", "u-sv-acc", "ketoan@saoviet.vn", "Lê Văn Kế Toán (Sao Việt)", "ACCOUNTANT", 0, None),
        ("COMP-001", "u-sv-admin", "admin@saoviet.vn", "Phạm Admin (Sao Việt)", "COMP_ADMIN", None, None),
        ("COMP-002", "u-bm-req", "binhminh@company.vn", "Hoàng Bình Minh", "REQUESTER", 20000000, None),
        ("COMP-003", "u-tp-admin", "tanphat@company.vn", "Đỗ Tân Phát", "COMP_ADMIN", 0, None),
        ("PLATFORM", "u-ap-owner", "anphat@officehub.vn", "Chủ Shop An Phát", "SHOP_OWNER", None, "SHOP-ANPHAT"),
        ("PLATFORM", "u-ml-owner", "minhlong@officehub.vn", "Chủ Shop Minh Long", "SHOP_OWNER", None, "SHOP-MINHLONG"),
        ("PLATFORM", "u-hg-owner", "hoanggia@officehub.vn", "Chủ Shop Hoàng Gia", "SHOP_OWNER", None, "SHOP-HOANGGIA"),
        ("PLATFORM", "u-platform", "admin@officehub.vn", "Admin Sàn OfficeHub", "PLATFORM_ADMIN", None, None),
    ]
    for comp_id, user_id, email, full_name, role, auto_limit, shop_id in users:
        store.put_item(
            "B2B_Users",
            {
                "pk": f"COMP#{comp_id}",
                "sk": f"USER#{user_id}",
                "user_id": user_id,
                "company_id": comp_id,
                "email": email,
                "password_hash": _DEFAULT_DEMO_PASSWORD_HASH,
                "cognito_sub": f"sub-{user_id}",
                "full_name": full_name,
                "role": role,
                "auto_approve_limit": auto_limit,
                "shop_id": shop_id,
                "created_at": now,
            },
        )

    # 5b. Company_Addresses (Default shipping addresses & VAT invoice profiles)
    default_addresses = [
        {
            "pk": "COMP#COMP-001",
            "sk": "ADDR#ADDR-SV-01",
            "address_id": "ADDR-SV-01",
            "company_id": "COMP-001",
            "label": "Trụ sở chính - Quận 1",
            "recipient_name": "Nguyễn Văn Mua",
            "phone": "0901234567",
            "address_line": "Tầng 12, Tòa nhà Bitexco, Quận 1, TP.HCM",
            "is_default": True,
            "created_at": now,
        },
        {
            "pk": "COMP#COMP-001",
            "sk": "INVOICE_INFO",
            "company_id": "COMP-001",
            "company_name": "Công ty TNHH Phần mềm Sao Việt",
            "tax_code": "0311111111",
            "tax_address": "Tầng 12, Tòa nhà Bitexco, Quận 1, TP.HCM",
            "invoice_email": "ketoan@saoviet.vn",
            "updated_at": now,
        },
        {
            "pk": "COMP#COMP-002",
            "sk": "ADDR#ADDR-BM-01",
            "address_id": "ADDR-BM-01",
            "company_id": "COMP-002",
            "label": "Văn phòng Bình Minh - Quận 3",
            "recipient_name": "Hoàng Bình Minh",
            "phone": "0902345678",
            "address_line": "120 Nguyễn Thị Minh Khai, Quận 3, TP.HCM",
            "is_default": True,
            "created_at": now,
        },
        {
            "pk": "COMP#COMP-002",
            "sk": "INVOICE_INFO",
            "company_id": "COMP-002",
            "company_name": "Công ty CP Xây dựng Bình Minh",
            "tax_code": "0312222222",
            "tax_address": "120 Nguyễn Thị Minh Khai, Quận 3, TP.HCM",
            "invoice_email": "binhminh@company.vn",
            "updated_at": now,
        },
    ]
    for addr in default_addresses:
        store.put_item("Company_Addresses", addr)

    # 6. Contract_Prices (Priority Tier 2 sample for COMP-001)
    store.put_item(
        "Contract_Prices",
        {
            "pk": "COMP#COMP-001",
            "sk": "CONTRACT#SHOP-ANPHAT#PEN-TL027",
            "company_id": "COMP-001",
            "shop_id": "SHOP-ANPHAT",
            "sku_code": "PEN-TL027",
            "contract_price": 42000,
            "valid_until": now + 86400 * 180,
            "status": "ACTIVE",
        },
    )

    # 7. RFQ_Quotes (Priority Tier 1 sample for COMP-001)
    store.put_item(
        "RFQ_Quotes",
        {
            "pk": "COMP#COMP-001",
            "sk": "RFQ#RFQ-2026-001",
            "rfq_id": "RFQ-2026-001",
            "company_id": "COMP-001",
            "shop_id": "SHOP-MINHLONG",
            "sku_code": "PRN-HP404DN",
            "quoted_price": 9200000,
            "min_qty": 1,
            "valid_until": now + 86400 * 30,
            "status": "ACCEPTED",
        },
    )

    return store.stats()


if __name__ == "__main__":
    summary = seed_all()
    non_empty = {k: v for k, v in summary.items() if v > 0}
    print("Seeded OfficeHub B2B core tables successfully:")
    for tbl, count in non_empty.items():
        print(f"  - {tbl}: {count} records")
