"""
Saga C3 — RefundOrUnlockCredit (Compensating Action for T3)
Idempotently reverses payment/credit locks when a downstream step (e.g. T4) fails:
- NET30: unlocks `locked_credit` on `B2B_Companies`
- WALLET: refunds balance via Person B's wallet hook or `Customer_Wallets`
- VIETQR: marks `Payment_Transactions` as `REFUND_PENDING` / `REFUNDED`
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, Optional

from backend.common.db import LocalDynamoDBStore, get_db


def handler(
    event: Dict[str, Any],
    context: Any = None,
    db: Optional[LocalDynamoDBStore] = None,
    wallet_hook: Optional[Callable[[str, str, int, str], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    store = db or get_db()
    now = int(time.time())
    order_id = event["orderId"]
    txn_id = f"TXN-{order_id}"
    txn_key = {"pk": f"ORDER#{order_id}", "sk": f"TXN#{txn_id}"}
    txn = store.get_item("Payment_Transactions", txn_key)

    if not txn:
        return {"orderId": order_id, "action": "NO_PAYMENT_FOUND", "compensated": True}

    current_status = txn.get("status")
    if current_status in ("UNLOCKED", "REFUNDED", "CANCELLED"):
        # Idempotent: already compensated
        return {"orderId": order_id, "action": "ALREADY_COMPENSATED", "status": current_status}

    method = txn.get("payment_method")
    company_id = txn.get("company_id")
    amount = int(txn.get("amount", 0))

    if method == "NET30" and current_status == "CREDIT_LOCKED":
        store.transact_write_items(
            [
                {
                    "Update": {
                        "TableName": "B2B_Companies",
                        "Key": {"pk": f"COMP#{company_id}", "sk": "PROFILE"},
                        "ExpressionAttributeValues": {":unlock_credit": amount},
                    }
                },
                {
                    "Update": {
                        "TableName": "Payment_Transactions",
                        "Key": txn_key,
                        "Updates": {"status": "UNLOCKED", "refunded_at": now},
                    }
                },
            ]
        )
        return {"orderId": order_id, "action": "CREDIT_UNLOCKED", "amount": amount}

    if method == "WALLET" and current_status == "PAID":
        if wallet_hook is not None:
            wallet_hook("REFUND", company_id, amount, order_id)
        else:
            wallet_key = {"pk": f"COMP#{company_id}", "sk": "WALLET"}
            wallet = store.get_item("Customer_Wallets", wallet_key)
            if wallet:
                store.update_item(
                    "Customer_Wallets",
                    wallet_key,
                    {"balance": int(wallet.get("balance", 0)) + amount},
                    expected_version=int(wallet.get("version", 1)),
                )
        store.update_item(
            "Payment_Transactions",
            txn_key,
            {"status": "REFUNDED", "refunded_at": now},
        )
        return {"orderId": order_id, "action": "WALLET_REFUNDED", "amount": amount}

    # VIETQR (either PAID -> REFUNDED or AWAITING_TRANSFER -> CANCELLED)
    new_status = "REFUNDED" if current_status == "PAID" else "CANCELLED"
    store.update_item(
        "Payment_Transactions",
        txn_key,
        {"status": new_status, "refunded_at": now},
    )
    return {"orderId": order_id, "action": f"VIETQR_{new_status}", "amount": amount}
