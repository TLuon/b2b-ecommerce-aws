"""Unified Local Runner (FastAPI) for Person A and Person B offline development.

Run:
    python -m backend.local_runner
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.api import (
    admin_router,
    ai_copilot_router,
    analytics_router,
    auth_router,
    catalog_cart,
    chat_router,
    flash_sales_router,
    orders,
    profile_notifications_router,
    purchase_requests,
    reviews_tickets_router,
    shops_ops,
    tenders_router,
    uploads,
    vouchers_router,
    wallet_router,
    wire_phase_b1_contracts,
    wire_phase_b4_event_handlers,
)
from backend.common.authz import DEMO_USERS, CurrentUser, Role, get_current_user
from backend.common.config import get_settings
from backend.common.contracts import get_fault_injection
from backend.common.db import get_db as get_person_a_db
from backend.common.errors import AppError, ForbiddenError
from backend.common.runtime_state import FAULT_INJECTION_STATE, reset_fault_injection
from backend.database.client import get_db
from backend.database.redis_client import get_cache
from backend.database.seed import seed_all, seed_if_empty
from backend.database.seed_person_a import seed_all as seed_person_a_all
from backend.database.tables import ALL_TABLES, PERSON_B_TABLES, REFERENCE_TABLES
from backend.saga.c1_cancel_order import RECOVERY_DLQ
from backend.saga.orchestrator import EVENTBRIDGE_OUTBOX


class FaultInjectionRequest(BaseModel):
    faultType: str | None = None
    enabled: bool | None = None
    mode: str | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize local DB/cache and ensure seed data exists on startup."""
    seed_if_empty()
    if sum(get_person_a_db().stats().values()) == 0:
        seed_person_a_all(reset=True)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="OfficeHub B2B Local Runner",
        version="1.0.0",
        description="Local Serverless Emulation for OfficeHub B2B Enterprise (Person A + Person B)",
        lifespan=lifespan,
    )

    allowed_origins = list(
        {
            settings.frontend_origin,
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        }
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    static_dir = Path(__file__).resolve().parent / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    app.include_router(uploads.router)

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    # ------------------------------------------------------------------
    # System & Meta Endpoints (Phase B0)
    # ------------------------------------------------------------------
    @app.get("/health", tags=["System"])
    def health_check() -> dict[str, Any]:
        db = get_db()
        cache = get_cache()
        cfg = get_settings()
        return {
            "status": "ok",
            "appEnv": cfg.app_env,
            "demoMode": cfg.demo_mode,
            "dbMode": db.mode,
            "cacheMode": cache.backend_mode,
            "faultInject": get_fault_injection(),
        }

    @app.get("/api/v1/meta/demo-users", tags=["Meta"])
    def list_demo_users(active_user: CurrentUser = Depends(get_current_user)) -> dict[str, Any]:
        return {
            "activeUser": active_user.model_dump(),
            "users": [u.model_dump() for u in DEMO_USERS.values()],
        }

    @app.get("/api/v1/meta/tables", tags=["Meta"])
    def list_tables_status() -> dict[str, Any]:
        db = get_db()
        person_b_summary = []
        for schema in PERSON_B_TABLES.values():
            person_b_summary.append(
                {
                    "baseName": schema.base_name,
                    "physicalName": schema.physical_name,
                    "owner": schema.owner,
                    "ttlAttr": schema.ttl_attr,
                    "recordCount": db.count_items(schema.base_name),
                }
            )
        reference_summary = []
        for schema in REFERENCE_TABLES.values():
            reference_summary.append(
                {
                    "baseName": schema.base_name,
                    "physicalName": schema.physical_name,
                    "owner": schema.owner,
                    "ttlAttr": schema.ttl_attr,
                    "recordCount": db.count_items(schema.base_name),
                }
            )
        return {
            "totalRegisteredTables": len(ALL_TABLES),
            "personBTableCount": len(PERSON_B_TABLES),
            "personBTables": person_b_summary,
            "referenceTables": reference_summary,
        }

    # ==================================================================
    # === PERSON A ROUTERS (Person A mounts routers here) ===
    # ==================================================================
    app.include_router(catalog_cart.router)
    app.include_router(purchase_requests.router)
    app.include_router(orders.router)
    app.include_router(shops_ops.router)

    @app.get("/api/v1/health", tags=["System"])
    def health_check_v1() -> dict[str, Any]:
        """Health check endpoint confirming Local Runner status (Person A Core)."""
        table_stats = get_person_a_db().stats()
        return {
            "status": "healthy",
            "service": "OfficeHub B2B Enterprise Local Runner",
            "mode": "LOCAL_OFFLINE",
            "timestamp": int(time.time()),
            "tables_count": len(table_stats),
            "total_records": sum(table_stats.values()),
            "fault_injection": FAULT_INJECTION_STATE,
            "eventbridge_events": len(EVENTBRIDGE_OUTBOX),
            "recovery_dlq_count": len(RECOVERY_DLQ),
        }

    @app.post("/api/v1/admin/demo/reset", tags=["Admin Demo"])
    def reset_demo_data() -> dict[str, Any]:
        """Reset in-memory and SQLite tables back to clean seed state."""
        reset_fault_injection()
        EVENTBRIDGE_OUTBOX.clear()
        RECOVERY_DLQ.clear()
        seed_all(reset=True)
        stats = seed_person_a_all(reset=True)
        return {
            "message": "Database reset to initial seed state.",
            "total_records": sum(stats.values()),
            "tables": {k: v for k, v in stats.items() if v > 0},
        }

    @app.get("/api/v1/admin/demo/fault-injection", tags=["Admin Demo"])
    def get_fault_injection_status() -> dict[str, Any]:
        """Retrieve current Chaos Engineering flags and Person B fault mode."""
        mode = get_fault_injection()
        return {
            "faults": FAULT_INJECTION_STATE,
            "mode": mode,
            "availableModes": ["NONE", "HOLD_FAIL", "PAYMENT_FAIL", "SHIPPING_FAIL"],
            "faultInject": mode,
        }

    @app.post("/api/v1/admin/demo/fault-injection", tags=["Admin Demo"])
    def set_fault_injection_v1(
        req: FaultInjectionRequest,
        active_user: CurrentUser = Depends(get_current_user),
    ) -> Any:
        """Toggle simulated faults for Saga rollback or Person B Chaos testing."""
        if req.mode is not None:
            if active_user.role != Role.PLATFORM_ADMIN:
                raise ForbiddenError("Chỉ PLATFORM_ADMIN mới được thay đổi Chaos mode.")
            from backend.api.admin import (
                SetFaultInjectionRequest,
                api_admin_set_fault_injection,
            )

            return api_admin_set_fault_injection(
                SetFaultInjectionRequest(mode=req.mode),
                admin=active_user,
            )
        if req.faultType is not None and req.enabled is not None:
            if req.faultType in FAULT_INJECTION_STATE:
                FAULT_INJECTION_STATE[req.faultType] = req.enabled
                return {
                    "message": f"Fault {req.faultType} set to {req.enabled}",
                    "current_state": FAULT_INJECTION_STATE,
                }
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "error": f"Unknown faultType: {req.faultType}. Valid types: {list(FAULT_INJECTION_STATE.keys())}"
                },
            )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"error": "Provide either 'mode' or ('faultType' and 'enabled')."},
        )

    # ==================================================================
    # === PERSON B ROUTERS (All 9 routers mounted across Phases B1..B3) ===
    # ==================================================================
    wire_phase_b1_contracts()
    wire_phase_b4_event_handlers()
    app.include_router(auth_router)
    app.include_router(profile_notifications_router)
    app.include_router(vouchers_router)
    app.include_router(wallet_router)
    app.include_router(flash_sales_router)
    app.include_router(tenders_router)
    app.include_router(chat_router)
    app.include_router(reviews_tickets_router)
    app.include_router(ai_copilot_router)
    app.include_router(analytics_router)
    app.include_router(admin_router)

    return app


app = create_app()


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "backend.local_runner:app",
        host=settings.backend_host,
        port=settings.backend_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
