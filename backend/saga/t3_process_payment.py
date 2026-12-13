"""
Saga T3 — ProcessPaymentOrVietQR (Pivot Step)
Handles 3 payment methods:
- NET30: Locks corporate credit limit atomically with Optimistic Lock (`version`)
- VIETQR: Generates dynamic Vietcombank VietQR payload & sets status `AWAITING_TRANSFER`
- WALLET: Invokes Person B's wallet hook or deducts from `Customer_Wallets` atomically
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, Optional

from backend.common.db import (
    InsufficientCreditError,
    LocalDynamoDBStore,
    OptimisticLockConflictError,
    get_db,
)
from backend.common.vietqr import generate_vietqr_payload
from backend.saga.errors import (
    CreditLimitExceededError,
    PaymentDeclinedError,
    SimulatedPayError,
)


def handler(
    event: Dict[str, Any],
    context: Any = None,
    db: Optional[LocalDynamoDBStore] = None,
    fault_injection: Optional[Dict[str, bool]] = None,
    wallet_hook: Optional[Callable[[str, str, int, str], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    if fault_injection and fault_injection.get("PAYMENT_FAIL"):
        raise SimulatedPayError("Chaos Engineering: Simulated payment failure (PAYMENT_FAIL=true).")

    store = db or get_db()
    now = int(time.time())
    order_id = event["orderId"]
    validated = event["validate"]["validated"]
    company_id = validated["companyId"]
    payment_method = validated["paymentMethod"]
    amount = int(validated["grandTotal"])
    txn_id = f"TXN-{order_id}"

    if payment_method == "NET30":
        comp_key = {"pk": f"COMP#{company_id}", "sk": "PROFILE"}
        for attempt in range(4):
            company = store.get_item("B2B_Companies", comp_key)
            if not company:
                raise PaymentDeclinedError(f"Không tìm thấy hồ sơ công nợ công ty {company_id}.")

            try:
                store.transact_write_items(
                    [
                        {
                            "Update": {
                                "TableName": "B2B_Companies",
                                "Key": comp_key,
                                "ConditionExpression": "credit_limit - locked_credit - used_credit >= :lock_credit AND version = :ver",
                                "ExpressionAttributeValues": {
                                    ":lock_credit": amount,
                                    ":ver": int(company["version"]),
                                },
                            }
                        },
                        {
                            "Put": {
                                "TableName": "Payment_Transactions",
                                "Item": {
                                    "pk": f"ORDER#{order_id}",
                                    "sk": f"TXN#{txn_id}",
                                    "txn_id": txn_id,
                                    "order_id": order_id,
                                    "company_id": company_id,
                                    "payment_method": "NET30",
                                    "amount": amount,
                                    "status": "CREDIT_LOCKED",
                                    "created_at": now,
                                    "updated_at": now,
                                },
                            }
                        },
                    ]
                )
                break
            except InsufficientCreditError as exc:
                raise CreditLimitExceededError(
                    f"Hạn mức công nợ Net-30 của {company_id} không đủ cho đơn {amount:,}đ.",
                    {"companyId": company_id, "requestedAmount": amount},
                ) from exc
            except OptimisticLockConflictError as exc:
                if attempt == 3:
                    raise PaymentDeclinedError(f"Xung đột khóa công nợ Net-30: {exc}") from exc

        return {
            "txnId": txn_id,
            "paymentMethod": "NET30",
            "amount": amount,
            "status": "CREDIT_LOCKED",
        }

    if payment_method == "VIETQR":
        qr = generate_vietqr_payload(order_id=order_id, amount=amount)
        store.put_item(
            "Payment_Transactions",
            {
                "pk": f"ORDER#{order_id}",
                "sk": f"TXN#{txn_id}",
                "txn_id": txn_id,
                "order_id": order_id,
                "company_id": company_id,
                "payment_method": "VIETQR",
                "amount": amount,
                "status": "AWAITING_TRANSFER",
                "bank_id": qr["bankId"],
                "bank_name": qr["bankName"],
                "account_no": qr["accountNo"],
                "account_name": qr["accountName"],
                "memo": qr["memo"],
                "vietqr_url": qr["vietqrUrl"],
                "expires_at": qr["expiresAt"],
                "created_at": now,
                "updated_at": now,
            },
        )
        store.update_item(
            "B2B_Orders",
            {"pk": f"ORDER#{order_id}", "sk": "META"},
            {"order_status": "AWAITING_PAYMENT"},
        )
        return {
            "txnId": txn_id,
            "paymentMethod": "VIETQR",
            "amount": amount,
            "status": "AWAITING_TRANSFER",
            "vietqr": qr,
        }

    if payment_method == "WALLET":
        # Integration Contract #2 with Person B
        if wallet_hook is not None:
            hook_res = wallet_hook("DEDUCT", company_id, amount, order_id)
            if not hook_res.get("ok"):
                raise PaymentDeclinedError(hook_res.get("message", "Số dư ví không đủ."))
        else:
            from backend.common.contracts import WalletDebitRequest, debit_wallet_contract
            from backend.common.errors import AppError

            try:
                debit_wallet_contract(
                    WalletDebitRequest(
                        company_id=company_id,
                        order_id=order_id,
                        amount=amount,
                        idempotency_key=f"SAGA-DEBIT-{order_id}",
                    )
                )
            except AppError as exc:
                raise PaymentDeclinedError(exc.message) from exc

        store.put_item(
            "Payment_Transactions",
            {
                "pk": f"ORDER#{order_id}",
                "sk": f"TXN#{txn_id}",
                "txn_id": txn_id,
                "order_id": order_id,
                "company_id": company_id,
                "payment_method": "WALLET",
                "amount": amount,
                "status": "PAID",
                "created_at": now,
                "updated_at": now,
            },
        )
        return {
            "txnId": txn_id,
            "paymentMethod": "WALLET",
            "amount": amount,
            "status": "PAID",
        }

    raise PaymentDeclinedError(f"Phương thức thanh toán không được hỗ trợ: {payment_method}")
