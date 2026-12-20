"""Schema registry for Person B's 11 DynamoDB tables plus minimal local reference tables."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from backend.common.config import full_table_name

TableOwner = Literal["A", "B", "SHARED"]


@dataclass(frozen=True)
class TableSchema:
    base_name: str
    pk_attr: str = "pk"
    sk_attr: str = "sk"
    gsis: tuple[str, ...] = field(default_factory=tuple)
    ttl_attr: str | None = None
    owner: TableOwner = "B"
    description: str = ""

    @property
    def physical_name(self) -> str:
        return full_table_name(self.base_name)


# Exact 11 tables owned by Person B (10-task-assignment-person-b.md section 3.1)
PERSON_B_TABLES: dict[str, TableSchema] = {
    "Platform_Vouchers": TableSchema(
        base_name="Platform_Vouchers",
        pk_attr="pk",
        sk_attr="sk",
        gsis=("status#valid_until",),
        owner="B",
        description="Platform-wide vouchers (OFFICEHUB10, FREESHIP50)",
    ),
    "Shop_Vouchers": TableSchema(
        base_name="Shop_Vouchers",
        pk_attr="pk",
        sk_attr="sk",
        gsis=("status",),
        owner="B",
        description="Shop-issued vouchers (ANPHAT50K, MINHLONG100K, HOANGGIA5P)",
    ),
    "Customer_Wallets": TableSchema(
        base_name="Customer_Wallets",
        pk_attr="pk",
        sk_attr="sk",
        owner="B",
        description="Enterprise OfficeHub wallet balance, reward points, membership tier, Optimistic Lock version",
    ),
    "Wallet_Transactions": TableSchema(
        base_name="Wallet_Transactions",
        pk_attr="pk",
        sk_attr="sk",
        gsis=("order_id",),
        owner="B",
        description="Wallet ledger for payments, Saga C3 refunds, and dispute refunds",
    ),
    "Flash_Sale_Campaigns": TableSchema(
        base_name="Flash_Sale_Campaigns",
        pk_attr="pk",
        sk_attr="sk",
        gsis=("status#ends_at",),
        owner="B",
        description="Flash Sale campaigns, countdown windows, and quota definitions synced with Redis",
    ),
    "B2B_Tenders": TableSchema(
        base_name="B2B_Tenders",
        pk_attr="pk",
        sk_attr="sk",
        gsis=("status#deadline",),
        owner="B",
        description="Reverse Auction B2B tenders opened by verified companies",
    ),
    "Tender_Bids": TableSchema(
        base_name="Tender_Bids",
        pk_attr="pk",
        sk_attr="sk",
        gsis=("shop_id#created_at",),
        owner="B",
        description="Competitive shop bids submitted for B2B tenders",
    ),
    "Chat_Messages": TableSchema(
        base_name="Chat_Messages",
        pk_attr="pk",
        sk_attr="sk",
        gsis=("is_read#created_at",),
        owner="B",
        description="Real-time Buyer <-> Shop chat messages (PK=CONV#{companyId}#{shopId})",
    ),
    "Support_Tickets": TableSchema(
        base_name="Support_Tickets",
        pk_attr="pk",
        sk_attr="sk",
        gsis=("shop_id#status",),
        owner="B",
        description="Post-sale dispute tickets (Maker-Checker) and product 1-5 star reviews",
    ),
    "Customer_Behavior_Events": TableSchema(
        base_name="Customer_Behavior_Events",
        pk_attr="pk",
        sk_attr="sk",
        gsis=("event_type#created_at",),
        ttl_attr="ttl_retention",
        owner="B",
        description="Clickstream CDP events (VIEW, SEARCH, ADD_CART, ABANDON) with 90-day TTL",
    ),
    "Idempotency_Records": TableSchema(
        base_name="Idempotency_Records",
        pk_attr="id",
        sk_attr="sort_key",
        ttl_attr="expiration",
        owner="B",
        description="Idempotency keys with TTL preventing duplicate debits/refunds/checkouts",
    ),
}

# Minimal reference tables from Person A / shared config so Person B can develop & test locally
REFERENCE_TABLES: dict[str, TableSchema] = {
    "B2B_Companies": TableSchema(
        base_name="B2B_Companies",
        owner="A",
        description="Reference company profiles, KYB status, Net-30 credit limits",
    ),
    "Shops": TableSchema(
        base_name="Shops",
        gsis=("status",),
        owner="A",
        description="Reference 3 active shops + 1 suspended test shop",
    ),
    "Products_Catalog": TableSchema(
        base_name="Products_Catalog",
        gsis=("shop_id", "category_id"),
        owner="A",
        description="Reference 10 SKUs with MOQ, increments, tiered prices, and VAT",
    ),
    "B2B_Orders": TableSchema(
        base_name="B2B_Orders",
        gsis=("COMP#{companyId}",),
        owner="A",
        description="Reference orders (also target for Tender-to-Order local stub)",
    ),
    "Shop_Settlements": TableSchema(
        base_name="Shop_Settlements",
        gsis=("status",),
        owner="A",
        description="Reference shop 5-6% commission settlements (adjusted on dispute refunds)",
    ),
    "System_Config": TableSchema(
        base_name="System_Config",
        owner="SHARED",
        description="Shared runtime flags (FAULT_INJECT Chaos Engineering panel & cross-shop bundles)",
    ),
}

# Remaining tables owned by Person A so both A & B share the unified SQLite/DynamoDB store
PERSON_A_TABLES: dict[str, TableSchema] = {
    "B2B_Users": TableSchema(base_name="B2B_Users", owner="A"),
    "Contract_Prices": TableSchema(base_name="Contract_Prices", owner="A"),
    "RFQ_Quotes": TableSchema(base_name="RFQ_Quotes", owner="A"),
    "B2B_Order_Items": TableSchema(base_name="B2B_Order_Items", owner="A"),
    "B2B_Shipments_Invoices": TableSchema(base_name="B2B_Shipments_Invoices", owner="A"),
    "Inventory_Stock": TableSchema(base_name="Inventory_Stock", owner="A"),
    "Inventory_Reservations": TableSchema(
        base_name="Inventory_Reservations", ttl_attr="expires_at", owner="A"
    ),
    "Payment_Transactions": TableSchema(base_name="Payment_Transactions", owner="A"),
    "Saga_Execution_Logs": TableSchema(base_name="Saga_Execution_Logs", owner="A"),
    "Shop_Notifications": TableSchema(base_name="Shop_Notifications", owner="A"),
    "Purchase_Requests": TableSchema(base_name="Purchase_Requests", owner="A"),
}

# Extended tables for Phase B1.2 (Buyer Notifications, Address/VAT Book, Wallet Top-ups/Credit Repay)
EXTENDED_TABLES: dict[str, TableSchema] = {
    "Buyer_Notifications": TableSchema(
        base_name="Buyer_Notifications",
        owner="B",
        description="Real-time notifications for B2B buyers (KYB, PR, RFQ bids, delivery, RMA refunds)",
    ),
    "Company_Addresses": TableSchema(
        base_name="Company_Addresses",
        owner="B",
        description="B2B shipping address book (ADDR#...) and VAT invoice profile (INVOICE_INFO)",
    ),
    "Wallet_Topups": TableSchema(
        base_name="Wallet_Topups",
        ttl_attr="expires_at",
        owner="B",
        description="Pending VietQR top-up and Net-30 credit repayment sessions with 15-minute TTL",
    ),
}

ALL_TABLES: dict[str, TableSchema] = {
    **PERSON_B_TABLES,
    **REFERENCE_TABLES,
    **PERSON_A_TABLES,
    **EXTENDED_TABLES,
}

PARQUET_ORDERS_SQLITE_DDL = """
CREATE TABLE IF NOT EXISTS parquet_orders (
    order_id TEXT PRIMARY KEY,
    shop_id TEXT NOT NULL,
    company_id TEXT NOT NULL,
    total_amount INTEGER NOT NULL,
    commission_amount INTEGER NOT NULL,
    created_date TEXT NOT NULL,
    status TEXT NOT NULL
)
"""


def get_table_schema(base_name: str) -> TableSchema:
    """Lookup registered TableSchema by logical base name."""
    if base_name not in ALL_TABLES:
        raise KeyError(f"Unknown table '{base_name}'. Registered tables: {list(ALL_TABLES.keys())}")
    return ALL_TABLES[base_name]
