"""CDP Clickstream Tracking (TTL 90d) & Serverless Athena SQL Data Lake API (FR-83, TC-18)."""

from __future__ import annotations

import os
import re
import time
import uuid
from typing import Any, Literal

import boto3
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.common.authz import CurrentUser, Role, get_current_user, require_roles
from backend.common.config import get_settings
from backend.common.errors import ForbiddenError, ValidationError
from backend.database.client import BaseDatabaseClient, get_db

router = APIRouter(prefix="/api/v1", tags=["Analytics & Data Lake"])

TTL_90_DAYS_SECONDS = 90 * 86400

SAMPLE_ATHENA_QUERIES: list[dict[str, str]] = [
    {
        "id": "revenue-by-shop",
        "title": "Doanh thu & tổng số đơn theo 3 Cửa hàng",
        "query": (
            "SELECT shop_id, COUNT(order_id) AS total_orders, SUM(total_amount) AS revenue "
            "FROM parquet_orders WHERE created_date >= '2026-11-01' "
            "GROUP BY shop_id ORDER BY revenue DESC;"
        ),
    },
    {
        "id": "commission-by-shop",
        "title": "Tổng hoa hồng sàn (5% - 6%) theo từng Cửa hàng",
        "query": (
            "SELECT shop_id, SUM(total_amount) AS gross_revenue, "
            "SUM(commission_amount) AS platform_commission, "
            "SUM(total_amount - commission_amount) AS net_shop_payout "
            "FROM parquet_orders GROUP BY shop_id ORDER BY platform_commission DESC;"
        ),
    },
    {
        "id": "revenue-by-company",
        "title": "Tổng giá trị mua sắm theo Doanh nghiệp (B2B Buyer)",
        "query": (
            "SELECT company_id, COUNT(order_id) AS order_count, SUM(total_amount) AS total_spend "
            "FROM parquet_orders GROUP BY company_id ORDER BY total_spend DESC;"
        ),
    },
    {
        "id": "daily-revenue-trend",
        "title": "Biến động doanh thu toàn sàn theo ngày",
        "query": (
            "SELECT created_date, COUNT(order_id) AS orders, SUM(total_amount) AS daily_revenue "
            "FROM parquet_orders GROUP BY created_date ORDER BY created_date ASC;"
        ),
    },
]


class TrackBehaviorEventRequest(BaseModel):
    event_type: Literal["VIEW", "SEARCH", "ADD_CART", "ABANDON", "PURCHASE"] = Field(alias="eventType")
    sku_code: str | None = Field(default=None, alias="skuCode")
    shop_id: str | None = Field(default=None, alias="shopId")
    category_id: str | None = Field(default=None, alias="categoryId")
    search_query: str | None = Field(default=None, alias="searchQuery", max_length=500)
    metadata: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class AthenaQueryRequest(BaseModel):
    query: str = Field(min_length=6, max_length=5000)


def track_behavior_event(
    payload: TrackBehaviorEventRequest,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Store clickstream event into Customer_Behavior_Events with 90-day DynamoDB TTL."""
    client = db or get_db()
    now = int(time.time())
    now_ms = int(time.time() * 1000)
    sku_part = (payload.sku_code or uuid.uuid4().hex[:6]).strip().upper()
    uid = uuid.uuid4().hex[:4]

    item: dict[str, Any] = {
        "pk": f"COMP#{user.company_id}",
        "sk": f"EVT#{now_ms:013d}#{sku_part}#{uid}",
        "company_id": user.company_id,
        "user_id": user.user_id,
        "event_type": payload.event_type,
        "sku_code": payload.sku_code.strip().upper() if payload.sku_code else None,
        "shop_id": payload.shop_id.strip() if payload.shop_id else None,
        "category_id": payload.category_id.strip().upper() if payload.category_id else None,
        "search_query": payload.search_query.strip() if payload.search_query else None,
        "metadata": payload.metadata,
        "created_at": now,
        "ttl_retention": now + TTL_90_DAYS_SECONDS,
    }
    client.put_item("Customer_Behavior_Events", item)
    return item


def _run_aws_athena_query(query: str) -> dict[str, Any]:
    """Execute read-only SQL directly against Amazon Athena S3 Data Lake in AWS mode."""
    settings = get_settings()
    athena = boto3.client("athena", region_name=settings.aws_region)
    database = os.getenv("ATHENA_DATABASE", "officehub_datalake")
    output_location = os.getenv("ATHENA_OUTPUT_S3", "s3://officehub-datalake-athena-results/")
    workgroup = os.getenv("ATHENA_WORKGROUP", "primary")

    start_resp = athena.start_query_execution(
        QueryString=query,
        QueryExecutionContext={"Database": database},
        ResultConfiguration={"OutputLocation": output_location},
        WorkGroup=workgroup,
    )
    exec_id = start_resp["QueryExecutionId"]

    state = "RUNNING"
    stats: dict[str, Any] = {}
    for _ in range(30):
        status_resp = athena.get_query_execution(QueryExecutionId=exec_id)
        qe = status_resp["QueryExecution"]
        state = qe["Status"]["State"]
        stats = qe.get("Statistics", {})
        if state in ("SUCCEEDED", "FAILED", "CANCELLED"):
            break
        time.sleep(0.5)

    if state != "SUCCEEDED":
        raise ValidationError(f"Athena query failed with state '{state}'", details={"queryExecutionId": exec_id})

    res_resp = athena.get_query_results(QueryExecutionId=exec_id)
    rows = res_resp.get("ResultSet", {}).get("Rows", [])
    if not rows:
        parsed_rows: list[dict[str, Any]] = []
    else:
        headers = [col.get("VarCharValue", f"col_{i}") for i, col in enumerate(rows[0].get("Data", []))]
        parsed_rows = []
        for row in rows[1:]:
            values = [col.get("VarCharValue") for col in row.get("Data", [])]
            parsed_rows.append(dict(zip(headers, values)))

    return {
        "queryExecutionId": exec_id,
        "mode": "aws_athena",
        "executionTimeMs": int(stats.get("EngineExecutionTimeInMillis", 0)),
        "dataScannedMb": round(int(stats.get("DataScannedInBytes", 0)) / (1024 * 1024), 3),
        "rowCount": len(parsed_rows),
        "results": parsed_rows,
    }


_FORBIDDEN_ATHENA_SQL = re.compile(
    r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|REPLACE|TRUNCATE|GRANT|REVOKE|MSCK|PRAGMA)\b",
    re.IGNORECASE,
)


def _validate_readonly_athena_sql(sql: str) -> str:
    """Enforce single read-only SELECT query before dispatching to either Local SQLite or AWS Athena."""
    cleaned = sql.strip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()
    if not cleaned or ";" in cleaned:
        raise ValidationError("Only a single SELECT statement is allowed")
    if not cleaned.upper().startswith("SELECT"):
        raise ValidationError("Athena query console only permits read-only SELECT statements")
    if _FORBIDDEN_ATHENA_SQL.search(cleaned):
        raise ValidationError("Forbidden SQL keyword detected in read-only query")
    return cleaned


def execute_athena_analytics_query(
    query: str,
    user: CurrentUser,
    *,
    db: BaseDatabaseClient | None = None,
) -> dict[str, Any]:
    """Run read-only analytical SQL on S3 Data Lake (AWS) or parquet_orders (Local)."""
    if user.role != Role.PLATFORM_ADMIN:
        raise ForbiddenError("Only PLATFORM_ADMIN can run Athena Data Lake SQL queries")

    cleaned = _validate_readonly_athena_sql(query)

    settings = get_settings()
    if settings.app_env == "aws":
        return _run_aws_athena_query(cleaned)

    client = db or get_db()
    t0 = time.perf_counter()
    rows = client.execute_readonly_sql(cleaned)
    elapsed_ms = max(1, int(round((time.perf_counter() - t0) * 1000.0)))
    exec_id = f"ath-exec-{uuid.uuid4().hex[:8]}"
    return {
        "queryExecutionId": exec_id,
        "mode": "local_parquet_simulator",
        "executionTimeMs": elapsed_ms,
        "dataScannedMb": round(max(0.2, len(rows) * 0.6), 2),
        "rowCount": len(rows),
        "results": rows,
    }


# ----------------------------------------------------------------------
# REST API Endpoints
# ----------------------------------------------------------------------
@router.post("/analytics/events", status_code=201)
def api_track_event(
    payload: TrackBehaviorEventRequest,
    user: CurrentUser = Depends(get_current_user),
) -> dict[str, Any]:
    recorded = track_behavior_event(payload, user)
    return {
        "recorded": True,
        "eventKey": recorded["sk"],
        "ttlRetention": recorded["ttl_retention"],
    }


@router.get("/admin/analytics/sample-queries")
def api_sample_athena_queries(
    _admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    return {"queries": SAMPLE_ATHENA_QUERIES}


@router.post("/admin/analytics/athena-query")
def api_run_athena_query(
    payload: AthenaQueryRequest,
    admin: CurrentUser = Depends(require_roles(Role.PLATFORM_ADMIN)),
) -> dict[str, Any]:
    return execute_athena_analytics_query(payload.query, admin)
