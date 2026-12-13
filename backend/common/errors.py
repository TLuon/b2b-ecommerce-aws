"""Standardized HTTP error hierarchy matching 04-api-spec.md and 08-test-plan.md."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base application exception rendered consistently as JSON by FastAPI / Lambda."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        error_code: str = "APP_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "errorCode": self.error_code,
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        return payload


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required", details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=401, error_code="UNAUTHORIZED", details=details)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Insufficient permissions", details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=403, error_code="FORBIDDEN", details=details)


class CompanyNotVerifiedError(AppError):
    def __init__(
        self,
        message: str = "Company KYB is not verified; checkout and tendering are blocked",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, status_code=403, error_code="COMPANY_NOT_VERIFIED", details=details)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=404, error_code="NOT_FOUND", details=details)


class OptimisticLockConflictError(AppError):
    def __init__(
        self,
        message: str = "Concurrent update detected (version mismatch)",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, status_code=409, error_code="OPTIMISTIC_LOCK_CONFLICT", details=details)


class WalletConflictError(AppError):
    def __init__(
        self,
        message: str = "Concurrent wallet modification detected",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, status_code=409, error_code="WALLET_CONFLICT", details=details)


class IdempotencyConflictError(AppError):
    def __init__(
        self,
        message: str = "A request with this Idempotency-Key is already in progress",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, status_code=409, error_code="IDEMPOTENCY_IN_PROGRESS", details=details)


class ValidationError(AppError):
    def __init__(self, message: str = "Invalid request input", details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=422, error_code="VALIDATION_ERROR", details=details)


class MoqViolationError(AppError):
    def __init__(self, message: str = "Quantity violates MOQ or order increment", details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=422, error_code="MOQ_VIOLATION", details=details)


class ShopNotActiveError(AppError):
    def __init__(self, message: str = "Shop is suspended or not active", details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=422, error_code="SHOP_NOT_ACTIVE", details=details)


class VoucherInvalidError(AppError):
    def __init__(self, message: str = "Voucher is invalid or ineligible", details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=422, error_code="VOUCHER_INVALID", details=details)


class FlashSaleSoldOutError(AppError):
    def __init__(self, message: str = "Flash Sale quota is sold out", details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status_code=422, error_code="FLASH_SALE_SOLD_OUT", details=details)


class InsufficientWalletBalanceError(AppError):
    def __init__(
        self,
        message: str = "Insufficient OfficeHub wallet balance",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, status_code=422, error_code="INSUFFICIENT_WALLET_BALANCE", details=details)
