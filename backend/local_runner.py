"""Unified Local Runner (FastAPI) for Person A and Person B offline development.

Run:
    python -m backend.local_runner
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api import (
    admin_router,
    ai_copilot_router,
    analytics_router,
    chat_router,
    flash_sales_router,
    reviews_tickets_router,
    tenders_router,
    vouchers_router,
    wallet_router,
    wire_phase_b1_contracts,
    wire_phase_b4_event_handlers,
)
from backend.common.authz import DEMO_USERS, CurrentUser, get_current_user
from backend.common.config import get_settings
from backend.common.contracts import get_fault_injection
from backend.common.errors import AppError
from backend.database.client import get_db
from backend.database.redis_client import get_cache
from backend.database.seed import seed_if_empty
from backend.database.tables import ALL_TABLES, PERSON_B_TABLES, REFERENCE_TABLES


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize local DB/cache and ensure seed data exists on startup."""
    seed_if_empty()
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
    # (Reserved for Person A: products, shops, cart, checkout, orders, shipments, notifications, webhooks)

    # ==================================================================
    # === PERSON B ROUTERS (All 9 routers mounted across Phases B1..B3) ===
    # ==================================================================
    wire_phase_b1_contracts()
    wire_phase_b4_event_handlers()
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
