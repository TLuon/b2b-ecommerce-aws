"""
Local Saga Orchestrator executing the exact state machine defined in
`aws/statemachine/checkout_saga.asl.json` (T0 -> T5, C3 -> C1, DLQ)
with Idempotency, Saga_Execution_Logs tracing, and EventBridge outbox.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Dict, List, Optional

from backend.common.db import LocalDynamoDBStore, get_db
from backend.common.idempotency import run_idempotent
from backend.saga import (
    c1_cancel_order,
    c2_release_hold,
    c3_refund_or_unlock,
    t0_validate_order,
    t1_create_pending_order,
    t2_hold_inventory,
    t3_process_payment,
    t4_create_shipments,
    t5_confirm_notify,
)
from backend.saga.errors import SagaError
from backend.saga.logger import get_saga_trace_by_order, log_saga_step

# Local EventBridge outbox for Integration Contract #2 inspection / Person B consumers
EVENTBRIDGE_OUTBOX: List[Dict[str, Any]] = []


def _default_eventbridge_publisher(event_name: str, payload: Dict[str, Any]) -> None:
    EVENTBRIDGE_OUTBOX.append(
        {
            "source": "officehub.marketplace",
            "detailType": event_name,
            "detail": payload,
            "publishedAt": int(time.time()),
        }
    )
    if event_name == "officehub.order.confirmed":
        from backend.common.contracts import OrderConfirmedEvent, publish_event

        evt = OrderConfirmedEvent(
            order_id=str(payload.get("orderId") or payload.get("order_id") or ""),
            company_id=str(payload.get("companyId") or payload.get("company_id") or ""),
            shop_ids=list(payload.get("shopIds") or payload.get("shop_ids") or []),
            total_amount=int(
                payload.get("totalAmount")
                or payload.get("grandTotal")
                or payload.get("total_amount")
                or 0
            ),
            payment_method=str(payload.get("paymentMethod") or payload.get("payment_method") or "NET30"),
            sub_orders=list(payload.get("subOrders") or payload.get("sub_orders") or []),
        )
        publish_event(event_name, evt.model_dump())


def _resolve_fault_injection(fault_injection: Optional[Dict[str, bool]]) -> Dict[str, bool]:
    from backend.common.contracts import get_fault_injection
    from backend.common.runtime_state import FAULT_INJECTION_STATE

    merged = dict(fault_injection if fault_injection is not None else FAULT_INJECTION_STATE)
    mode = get_fault_injection()
    if mode and mode != "NONE":
        merged[mode] = True
    return merged


def _format_error(exc: Exception) -> Dict[str, Any]:
    if isinstance(exc, SagaError):
        return exc.to_dict()
    return {"Error": exc.__class__.__name__, "Cause": str(exc)}


def _run_step(
    state: Dict[str, Any],
    seq: int,
    step_name: str,
    fn: Callable[[], Dict[str, Any]],
    db: LocalDynamoDBStore,
    waiting_if: Optional[Callable[[Dict[str, Any]], bool]] = None,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    try:
        res = fn()
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        status = "WAITING" if (waiting_if and waiting_if(res)) else "SUCCEEDED"
        log_saga_step(
            saga_id=state["sagaId"],
            order_id=state["orderId"],
            seq=seq,
            step_name=step_name,
            status=status,
            detail=res,
            duration_ms=elapsed_ms,
            db=db,
        )
        return res
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        err_dict = _format_error(exc)
        log_saga_step(
            saga_id=state["sagaId"],
            order_id=state["orderId"],
            seq=seq,
            step_name=step_name,
            status="FAILED",
            error=err_dict,
            duration_ms=elapsed_ms,
            db=db,
        )
        raise


def _run_compensation(
    state: Dict[str, Any],
    start_seq: int,
    steps: List[str],
    db: LocalDynamoDBStore,
    wallet_hook: Optional[Callable[[str, str, int, str], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Execute compensating steps in order (e.g. ['C3', 'C2', 'C1'] or ['C2', 'C1'])."""
    seq = start_seq
    try:
        for code in steps:
            t0 = time.perf_counter()
            if code == "C3":
                res = c3_refund_or_unlock.handler(state, db=db, wallet_hook=wallet_hook)
                state["c3"] = res
                step_name = "C3_RefundOrUnlockCredit"
            elif code == "C2":
                res = c2_release_hold.handler(state, db=db)
                state["c2"] = res
                step_name = "C2_ReleaseInventoryHold"
            elif code == "C1":
                res = c1_cancel_order.handler(state, db=db)
                state["c1"] = res
                step_name = "C1_CancelOrder"
            else:
                continue

            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            log_saga_step(
                saga_id=state["sagaId"],
                order_id=state["orderId"],
                seq=seq,
                step_name=step_name,
                status="COMPENSATED",
                detail=res,
                duration_ms=elapsed_ms,
                db=db,
            )
            seq += 1

        final_order_status = state.get("c1", {}).get("status", "CANCELLED_COMPENSATED")
        return {
            "ok": False,
            "orderId": state["orderId"],
            "sagaId": state["sagaId"],
            "orderStatus": final_order_status,
            "error": state.get("error"),
            "compensatedSteps": steps,
            "trace": get_saga_trace_by_order(state["orderId"], db=db),
        }
    except Exception as comp_exc:
        comp_err = _format_error(comp_exc)
        dlq_msg = c1_cancel_order.mark_manual_recovery(state, comp_err, db=db)
        log_saga_step(
            saga_id=state["sagaId"],
            order_id=state["orderId"],
            seq=seq,
            step_name="MarkManualRecovery_DLQ",
            status="MANUAL_RECOVERY",
            detail=dlq_msg,
            error=comp_err,
            db=db,
        )
        return {
            "ok": False,
            "orderId": state["orderId"],
            "sagaId": state["sagaId"],
            "orderStatus": "MANUAL_RECOVERY_REQUIRED",
            "error": state.get("error"),
            "compensationError": comp_err,
            "dlq": dlq_msg,
            "trace": get_saga_trace_by_order(state["orderId"], db=db),
        }


def _execute_t4_and_t5(
    state: Dict[str, Any],
    start_seq: int,
    db: LocalDynamoDBStore,
    fault_injection: Optional[Dict[str, bool]] = None,
    wallet_hook: Optional[Callable[[str, str, int, str], Dict[str, Any]]] = None,
    eventbridge_publisher: Optional[Callable[[str, Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    # T4: CreateShipmentOrders
    try:
        t4_res = _run_step(
            state,
            seq=start_seq,
            step_name="T4_CreateShipmentOrders",
            fn=lambda: t4_create_shipments.handler(state, db=db, fault_injection=fault_injection),
            db=db,
        )
        state["shipments"] = t4_res
    except Exception as exc:
        state["error"] = _format_error(exc)
        # T4 failed after T3 succeeded -> MUST run C3 -> C2 -> C1
        return _run_compensation(
            state, start_seq=start_seq + 1, steps=["C3", "C2", "C1"], db=db, wallet_hook=wallet_hook
        )

    # T5: ConfirmOrderAndNotify
    pub = eventbridge_publisher or _default_eventbridge_publisher
    t5_res = _run_step(
        state,
        seq=start_seq + 1,
        step_name="T5_ConfirmOrderAndNotify",
        fn=lambda: t5_confirm_notify.handler(state, db=db, eventbridge_publisher=pub),
        db=db,
    )
    state["confirm"] = t5_res

    return {
        "ok": True,
        "orderId": state["orderId"],
        "sagaId": state["sagaId"],
        "orderStatus": "CONFIRMED",
        "paymentMethod": state["validate"]["validated"]["paymentMethod"],
        "grandTotal": state["validate"]["validated"]["grandTotal"],
        "shopIds": state["validate"]["validated"]["shopIds"],
        "shipmentIds": t4_res["shipmentIds"],
        "notificationsSent": t5_res["notificationsSent"],
        "trace": get_saga_trace_by_order(state["orderId"], db=db),
    }


def start_checkout_saga(
    company_id: str,
    items: List[Dict[str, Any]],
    payment_method: str = "VIETQR",
    shipping_address: str = "",
    user_id: str = "",
    voucher_codes: Optional[List[str]] = None,
    idempotency_key: Optional[str] = None,
    order_id: Optional[str] = None,
    db: Optional[LocalDynamoDBStore] = None,
    fault_injection: Optional[Dict[str, bool]] = None,
    voucher_hook: Optional[Callable[[Dict[str, Any], List[str]], Dict[str, Any]]] = None,
    wallet_hook: Optional[Callable[[str, str, int, str], Dict[str, Any]]] = None,
    eventbridge_publisher: Optional[Callable[[str, Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """Entry point for POST /orders/checkout & PR approval."""
    store = db or get_db()
    resolved_faults = _resolve_fault_injection(fault_injection)

    def _run() -> Dict[str, Any]:
        oid = order_id or f"ORD-{time.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        sid = f"SAGA-{uuid.uuid4().hex[:8].upper()}"

        state: Dict[str, Any] = {
            "orderId": oid,
            "sagaId": sid,
            "companyId": company_id,
            "userId": user_id,
            "items": items,
            "paymentMethod": payment_method.upper(),
            "shippingAddress": shipping_address,
            "voucherCodes": voucher_codes or [],
        }

        # T0: ValidateOrderInput
        try:
            t0_res = _run_step(
                state,
                seq=1,
                step_name="T0_ValidateOrderInput",
                fn=lambda: t0_validate_order.handler(state, db=store, voucher_hook=voucher_hook),
                db=store,
            )
            state["validate"] = {"validated": t0_res}
        except Exception as exc:
            err = _format_error(exc)
            return {
                "ok": False,
                "orderId": oid,
                "sagaId": sid,
                "orderStatus": "VALIDATION_FAILED",
                "error": err,
                "trace": get_saga_trace_by_order(oid, db=store),
            }

        # T1: CreatePendingOrder
        t1_res = _run_step(
            state,
            seq=2,
            step_name="T1_CreatePendingOrder",
            fn=lambda: t1_create_pending_order.handler(state, db=store),
            db=store,
        )
        state["pendingOrder"] = t1_res

        # T2: HoldInventoryItems
        try:
            t2_res = _run_step(
                state,
                seq=3,
                step_name="T2_HoldInventoryItems",
                fn=lambda: t2_hold_inventory.handler(state, db=store, fault_injection=fault_injection),
                db=store,
            )
            state["hold"] = t2_res
        except Exception as exc:
            state["error"] = _format_error(exc)
            # T2 failed -> no inventory held -> run C1 only
            return _run_compensation(state, start_seq=4, steps=["C1"], db=store, wallet_hook=wallet_hook)

        # T3: ProcessPaymentOrVietQR (Pivot Step)
        try:
            t3_res = _run_step(
                state,
                seq=4,
                step_name="T3_ProcessPaymentOrVietQR",
                fn=lambda: t3_process_payment.handler(
                    state, db=store, fault_injection=resolved_faults, wallet_hook=wallet_hook
                ),
                db=store,
                waiting_if=lambda r: r.get("status") == "AWAITING_TRANSFER",
            )
            state["payment"] = t3_res
        except Exception as exc:
            state["error"] = _format_error(exc)
            # T3 failed -> payment NOT taken -> run C2 -> C1 (no C3 needed per 05-saga-asl.md)
            return _run_compensation(
                state, start_seq=5, steps=["C2", "C1"], db=store, wallet_hook=wallet_hook
            )

        # If VIETQR -> pause at WaitOnlinePayment until customer confirms transfer
        if t3_res.get("status") == "AWAITING_TRANSFER":
            store.update_item(
                "B2B_Orders",
                {"pk": f"ORDER#{oid}", "sk": "META"},
                {"saga_state_snapshot": state},
            )
            return {
                "ok": True,
                "orderId": oid,
                "sagaId": sid,
                "orderStatus": "AWAITING_PAYMENT",
                "paymentMethod": "VIETQR",
                "grandTotal": state["validate"]["validated"]["grandTotal"],
                "shopIds": state["validate"]["validated"]["shopIds"],
                "vietqr": t3_res["vietqr"],
                "trace": get_saga_trace_by_order(oid, db=store),
            }

        # NET30 / WALLET -> proceed directly to T4 -> T5
        return _execute_t4_and_t5(
            state,
            start_seq=5,
            db=store,
            fault_injection=resolved_faults,
            wallet_hook=wallet_hook,
            eventbridge_publisher=eventbridge_publisher,
        )

    if idempotency_key:
        return run_idempotent(
            idempotency_key=idempotency_key,
            sort_key=f"CHECKOUT#{company_id}",
            fn=_run,
            db=store,
        )
    return _run()


def resume_after_vietqr_confirm(
    order_id: str,
    gateway_ref: Optional[str] = None,
    db: Optional[LocalDynamoDBStore] = None,
    fault_injection: Optional[Dict[str, bool]] = None,
    wallet_hook: Optional[Callable[[str, str, int, str], Dict[str, Any]]] = None,
    eventbridge_publisher: Optional[Callable[[str, Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Resumes a paused VIETQR Saga after bank transfer confirmation (simulates Step Functions SendTaskSuccess).
    Updates Payment_Transactions -> PAID, then executes T4 -> T5 (or C3 -> C2 -> C1 on failure).
    """
    store = db or get_db()
    resolved_faults = _resolve_fault_injection(fault_injection)
    order_key = {"pk": f"ORDER#{order_id}", "sk": "META"}
    order = store.get_item("B2B_Orders", order_key)
    if not order:
        raise ValueError(f"Không tìm thấy đơn hàng {order_id}.")

    if order.get("order_status") == "CONFIRMED":
        return {
            "ok": True,
            "orderId": order_id,
            "sagaId": order.get("saga_id"),
            "orderStatus": "CONFIRMED",
            "idempotentReplay": True,
            "trace": get_saga_trace_by_order(order_id, db=store),
        }

    if order.get("order_status") != "AWAITING_PAYMENT":
        raise ValueError(
            f"Đơn hàng {order_id} đang ở trạng thái {order.get('order_status')}, không thể xác nhận chuyển khoản."
        )

    state = order.get("saga_state_snapshot")
    if not state:
        raise ValueError(f"Thiếu saga_state_snapshot cho đơn {order_id}.")

    now = int(time.time())
    txn_id = f"TXN-{order_id}"
    store.update_item(
        "Payment_Transactions",
        {"pk": f"ORDER#{order_id}", "sk": f"TXN#{txn_id}"},
        {
            "status": "PAID",
            "gateway_ref": gateway_ref or f"VCB-{now}",
            "paid_at": now,
        },
    )
    log_saga_step(
        saga_id=state["sagaId"],
        order_id=order_id,
        seq=5,
        step_name="T3_VietQRTransferConfirmed",
        status="SUCCEEDED",
        detail={"txnId": txn_id, "gatewayRef": gateway_ref or f"VCB-{now}"},
        db=store,
    )

    return _execute_t4_and_t5(
        state,
        start_seq=6,
        db=store,
        fault_injection=resolved_faults,
        wallet_hook=wallet_hook,
        eventbridge_publisher=eventbridge_publisher,
    )
