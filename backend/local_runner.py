"""
Local Runner server for OfficeHub B2B Enterprise.
FastAPI-based offline simulation of AWS API Gateway, DynamoDB, and Step Functions.
Runs on http://localhost:8000
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.api import catalog_cart, orders, purchase_requests, shops_ops
from backend.common.db import get_db
from backend.common.runtime_state import FAULT_INJECTION_STATE, reset_fault_injection
from backend.database.seed import seed_all
from backend.saga.c1_cancel_order import RECOVERY_DLQ
from backend.saga.orchestrator import EVENTBRIDGE_OUTBOX

app = FastAPI(
    title="OfficeHub B2B Enterprise - Local Runner (Person A Core)",
    description="Offline Dev Server simulating AWS Serverless architecture (API Gateway + DynamoDB + Step Functions)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Person A's 4 API routers (12+ endpoints)
app.include_router(catalog_cart.router)
app.include_router(purchase_requests.router)
app.include_router(orders.router)
app.include_router(shops_ops.router)

# Auto-seed database on startup
seed_all(reset=True)


@app.get("/api/v1/health")
def health_check():
    """Health check endpoint confirming Local Runner status."""
    db = get_db()
    table_stats = db.stats()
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


@app.post("/api/v1/admin/demo/reset")
def reset_demo_data():
    """Reset in-memory tables back to clean seed state (useful between demo scenarios)."""
    reset_fault_injection()
    EVENTBRIDGE_OUTBOX.clear()
    RECOVERY_DLQ.clear()
    stats = seed_all(reset=True)
    return {
        "message": "Database reset to initial seed state.",
        "total_records": sum(stats.values()),
        "tables": {k: v for k, v in stats.items() if v > 0},
    }


class FaultInjectionRequest(BaseModel):
    faultType: str
    enabled: bool


@app.get("/api/v1/admin/demo/fault-injection")
def get_fault_injection_status():
    """Retrieve current Chaos Engineering flags."""
    return {"faults": FAULT_INJECTION_STATE}


@app.post("/api/v1/admin/demo/fault-injection")
def set_fault_injection(req: FaultInjectionRequest):
    """Toggle simulated faults for Saga rollback testing."""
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


if __name__ == "__main__":
    import uvicorn

    print("\n" + "=" * 60)
    print("OfficeHub B2B Enterprise Local Runner: http://localhost:8000")
    print("Swagger UI Docs: http://localhost:8000/docs")
    print("=" * 60 + "\n")
    uvicorn.run("backend.local_runner:app", host="0.0.0.0", port=8000, reload=True)
