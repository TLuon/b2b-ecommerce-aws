"""
Dynamic VietQR generator conforming to Vietcombank / NAPAS 247 (img.vietqr.io).
Generates exact-amount QR URLs with deterministic order transfer memo `DH-{orderId}`.
"""

from __future__ import annotations

import time
from typing import Any, Dict
from urllib.parse import quote

from backend.database.seed import VIETQR_CONFIG


def build_transfer_memo(order_id: str) -> str:
    """Return standardized bank transfer memo `DH-{orderId}`."""
    clean_id = order_id.strip().upper()
    if clean_id.startswith("DH-"):
        return clean_id
    return f"DH-{clean_id}"


def generate_vietqr_payload(
    order_id: str,
    amount: int,
    expires_in_seconds: int = 900,
    *,
    memo_override: str | None = None,
    purpose: str = "ORDER_PAYMENT",
) -> Dict[str, Any]:
    """
    Generate VietQR dynamic payment payload & image URL.
    Supports:
    - ORDER_PAYMENT (default memo `DH-{orderId}`)
    - WALLET_TOPUP  (memo_override `TOPUP-{companyId}-{code}`)
    - CREDIT_REPAY  (memo_override `REPAY-{companyId}-{code}`)
    """
    if amount <= 0:
        raise ValueError(f"VietQR amount must be positive, got {amount}")

    bank_id = VIETQR_CONFIG["bankId"]
    account_no = VIETQR_CONFIG["accountNo"]
    account_name = VIETQR_CONFIG["accountName"]
    template = VIETQR_CONFIG["template"]
    endpoint = VIETQR_CONFIG["qrEndpoint"]

    memo = memo_override.strip().upper() if memo_override else build_transfer_memo(order_id)
    qr_url = (
        f"{endpoint}/{bank_id}-{account_no}-{template}.png"
        f"?amount={int(amount)}"
        f"&addInfo={quote(memo)}"
        f"&accountName={quote(account_name)}"
    )

    now = int(time.time())
    return {
        "orderId": order_id,
        "purpose": purpose,
        "bankId": bank_id,
        "bankName": VIETQR_CONFIG["bankName"],
        "accountNo": account_no,
        "accountName": account_name,
        "amount": int(amount),
        "memo": memo,
        "vietqrUrl": qr_url,
        "createdAt": now,
        "expiresAt": now + expires_in_seconds,
    }
