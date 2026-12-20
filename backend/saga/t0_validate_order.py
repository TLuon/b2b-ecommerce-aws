"""
Saga T0 — ValidateOrderInput
Validates:
- Company exists and KYB status is VERIFIED
- Payment method is supported (NET30 | VIETQR | WALLET)
- All SKUs exist, belong to ACTIVE shops, pass MOQ/increment rules
- Re-computes authoritative 4-tier pricing from DB (never trusts client prices)
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from backend.common.db import LocalDynamoDBStore, get_db
from backend.common.pricing import PricingError, calculate_cart_pricing
from backend.saga.errors import CompanySuspendedError, ValidationError

SUPPORTED_PAYMENT_METHODS = {"NET30", "VIETQR", "WALLET"}


def handler(
    event: Dict[str, Any],
    context: Any = None,
    db: Optional[LocalDynamoDBStore] = None,
    voucher_hook: Optional[Callable[[Dict[str, Any], List[str]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    store = db or get_db()
    company_id = event.get("companyId")
    items = event.get("items") or []
    payment_method = str(event.get("paymentMethod", "VIETQR")).upper()
    voucher_codes = event.get("voucherCodes") or []

    if not company_id:
        raise ValidationError("Thiếu mã doanh nghiệp (companyId).")

    if payment_method not in SUPPORTED_PAYMENT_METHODS:
        raise ValidationError(
            f"Phương thức thanh toán không hợp lệ: {payment_method}. "
            f"Chỉ hỗ trợ: {sorted(SUPPORTED_PAYMENT_METHODS)}."
        )

    company = store.get_item("B2B_Companies", {"pk": f"COMP#{company_id}", "sk": "PROFILE"})
    if not company:
        raise ValidationError(f"Không tìm thấy doanh nghiệp {company_id}.")

    if company.get("kyb_status") != "VERIFIED":
        raise CompanySuspendedError(
            f"Doanh nghiệp {company_id} đang ở trạng thái {company.get('kyb_status')}, "
            "chưa được duyệt KYB nên không thể đặt hàng.",
            {"companyId": company_id, "kybStatus": company.get("kyb_status")},
        )

    try:
        cart = calculate_cart_pricing(
            items=items,
            company_id=company_id,
            voucher_codes=voucher_codes,
            db=store,
            voucher_hook=voucher_hook,
        )
    except PricingError as exc:
        raise ValidationError(exc.message, {"code": exc.code, **exc.details}) from exc

    return {
        "companyId": company_id,
        "companyName": company.get("name") or company.get("company_name") or company_id,
        "paymentMethod": payment_method,
        "shopGroups": cart["shopGroups"],
        "items": cart["items"],
        "shopIds": [g["shopId"] for g in cart["shopGroups"]],
        "subtotal": cart["subtotal"],
        "vatAmount": cart["vatAmount"],
        "voucherDiscount": cart.get("voucherDiscount", 0),
        "grandTotal": cart["grandTotal"],
    }
