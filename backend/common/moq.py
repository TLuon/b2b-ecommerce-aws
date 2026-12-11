"""
MOQ (Minimum Order Quantity) & Order Increment validation rules for OfficeHub B2B.
Used by both REST APIs (cart pricing, product detail) and Saga T0 (ValidateOrderInput).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class MOQValidationResult:
    valid: bool
    sku_code: str
    qty: int
    moq: int
    order_increment: int
    error_code: Optional[str] = None
    message: Optional[str] = None
    suggested_qty: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "skuCode": self.sku_code,
            "qty": self.qty,
            "moq": self.moq,
            "orderIncrement": self.order_increment,
            "errorCode": self.error_code,
            "message": self.message,
            "suggestedQty": self.suggested_qty,
        }


def validate_moq_and_increment(product: Dict[str, Any], qty: int) -> MOQValidationResult:
    """
    Validate B2B quantity constraints for a product SKU:
    1. qty must be a positive integer >= moq
    2. (qty - moq) must be divisible by order_increment
    """
    sku_code = str(product.get("sku_code") or product.get("product_id") or "")
    moq = int(product.get("moq", 1))
    increment = max(1, int(product.get("order_increment", 1)))

    if not isinstance(qty, int) or qty <= 0:
        return MOQValidationResult(
            valid=False,
            sku_code=sku_code,
            qty=qty if isinstance(qty, int) else 0,
            moq=moq,
            order_increment=increment,
            error_code="INVALID_QUANTITY",
            message=f"Số lượng đặt mua cho {sku_code} phải là số nguyên dương.",
            suggested_qty=moq,
        )

    if qty < moq:
        return MOQValidationResult(
            valid=False,
            sku_code=sku_code,
            qty=qty,
            moq=moq,
            order_increment=increment,
            error_code="BELOW_MOQ",
            message=f"SKU {sku_code} yêu cầu số lượng tối thiểu (MOQ) là {moq} (bạn đang chọn {qty}).",
            suggested_qty=moq,
        )

    remainder = (qty - moq) % increment
    if remainder != 0:
        suggested = qty + (increment - remainder)
        return MOQValidationResult(
            valid=False,
            sku_code=sku_code,
            qty=qty,
            moq=moq,
            order_increment=increment,
            error_code="INVALID_INCREMENT",
            message=(
                f"SKU {sku_code} phải đặt theo bội số bước nhảy {increment} tính từ MOQ {moq} "
                f"(gợi ý: {suggested})."
            ),
            suggested_qty=suggested,
        )

    return MOQValidationResult(
        valid=True,
        sku_code=sku_code,
        qty=qty,
        moq=moq,
        order_increment=increment,
    )
