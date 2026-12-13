"""EventBridge Event-Driven Subscribers (Contract C3: officehub.order.confirmed -> Wallet + CDP + Data Lake + SNS)."""

from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import boto3

from backend.api.analytics import TTL_90_DAYS_SECONDS
from backend.common.config import get_settings
from backend.common.contracts import (
    OrderConfirmedEvent,
    credit_loyalty_points_contract,
    register_local_event_handler,
)
from backend.database.client import BaseDatabaseClient, get_db, run_idempotent


def _send_sns_confirmation(event_obj: OrderConfirmedEvent) -> dict[str, Any]:
    """Publish order confirmation notification via Amazon SNS (AWS) or simulate locally."""
    settings = get_settings()
    topic_arn = os.getenv("ALERT_SNS_TOPIC_ARN", "").strip()
    subject = f"[OfficeHub B2B] Xác nhận đơn hàng {event_obj.order_id}"
    message = (
        f"Đơn hàng {event_obj.order_id} của doanh nghiệp {event_obj.company_id} đã được xác nhận.\n"
        f"- Các cửa hàng: {', '.join(event_obj.shop_ids)}\n"
        f"- Tổng thanh toán: {event_obj.total_amount:,} VNĐ\n"
        f"- Phương thức: {event_obj.payment_method}"
    )

    if settings.app_env == "aws" and topic_arn:
        sns = boto3.client("sns", region_name=settings.aws_region)
        resp = sns.publish(TopicArn=topic_arn, Subject=subject[:100], Message=message)
        return {"snsStatus": "PUBLISHED", "messageId": resp.get("MessageId")}

    return {"snsStatus": "LOCAL_SIMULATED", "subject": subject}


def _sync_local_parquet_orders(
    event_obj: OrderConfirmedEvent,
    *,
    db: BaseDatabaseClient,
) -> int:
    """Mirror confirmed order into local parquet_orders so Athena SQL reflects new revenue immediately."""
    settings = get_settings()
    if settings.app_env != "local" or not event_obj.shop_ids:
        return 0

    created_date = datetime.fromtimestamp(event_obj.confirmed_at, tz=timezone.utc).strftime("%Y-%m-%d")
    shop_count = len(event_obj.shop_ids)
    base_share = event_obj.total_amount // shop_count
    remainder = event_obj.total_amount % shop_count

    written = 0
    for idx, shop_id in enumerate(event_obj.shop_ids):
        share_amount = base_share + (remainder if idx == 0 else 0)
        shop = db.get_item("Shops", f"SHOP#{shop_id}", "PROFILE")
        comm_rate = float(shop.get("commission_rate", 0.05)) if shop else 0.05
        comm_amount = int(round(share_amount * comm_rate))
        db.upsert_parquet_order(
            {
                "order_id": f"{event_obj.order_id}-{shop_id}",
                "shop_id": shop_id,
                "company_id": event_obj.company_id,
                "total_amount": share_amount,
                "commission_amount": comm_amount,
                "created_date": created_date,
                "status": "CONFIRMED",
            }
        )
        written += 1
    return written


def handle_order_confirmed(
    detail_type: str,
    payload: dict[str, Any],
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Contract C3 subscriber invoked on EventBridge 'officehub.order.confirmed'."""
    event_obj = OrderConfirmedEvent(**payload)
    client = db or get_db()

    # 1. Credit loyalty points & auto-upgrade membership tier (idempotent via LOYALTY#{order_id})
    loyalty_result = credit_loyalty_points_contract(
        event_obj.company_id,
        event_obj.order_id,
        event_obj.total_amount,
    )

    # 2. Record CDP PURCHASE clickstream event with 90-day TTL (idempotent)
    def _record_cdp() -> dict[str, Any]:
        now = int(time.time())
        now_ms = int(time.time() * 1000)
        uid = uuid.uuid4().hex[:4]
        item = {
            "pk": f"COMP#{event_obj.company_id}",
            "sk": f"EVT#{now_ms:013d}#ORDER#{event_obj.order_id}#{uid}",
            "company_id": event_obj.company_id,
            "event_type": "PURCHASE",
            "order_id": event_obj.order_id,
            "shop_ids": event_obj.shop_ids,
            "total_amount": event_obj.total_amount,
            "payment_method": event_obj.payment_method,
            "created_at": now,
            "ttl_retention": now + TTL_90_DAYS_SECONDS,
        }
        client.put_item("Customer_Behavior_Events", item)
        return {"recorded": True, "eventSk": item["sk"]}

    cdp_result = run_idempotent(
        f"EVT_CDP#{event_obj.order_id}",
        _record_cdp,
        ttl_seconds=86400,
        db=client,
    )

    # 3. Mirror into local parquet_orders when running locally
    parquet_rows_synced = _sync_local_parquet_orders(event_obj, db=client)

    # 4. Publish SNS confirmation alert
    sns_result = _send_sns_confirmation(event_obj)

    return {
        "detailType": detail_type,
        "orderId": event_obj.order_id,
        "companyId": event_obj.company_id,
        "loyalty": loyalty_result,
        "cdp": cdp_result,
        "parquetRowsSynced": parquet_rows_synced,
        "sns": sns_result,
    }


def wire_phase_b4_event_handlers() -> None:
    """Register local EventBridge subscriber for 'officehub.order.confirmed' (Contract C3)."""
    register_local_event_handler("officehub.order.confirmed", handle_order_confirmed)


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    """AWS Lambda entrypoint triggered by Amazon EventBridge Rule."""
    from backend.api import wire_phase_b1_contracts

    wire_phase_b1_contracts()
    detail_type = str(event.get("detail-type") or "officehub.order.confirmed")
    raw_detail = event.get("detail", {})
    payload = json.loads(raw_detail) if isinstance(raw_detail, str) else dict(raw_detail)
    return handle_order_confirmed(detail_type, payload)
