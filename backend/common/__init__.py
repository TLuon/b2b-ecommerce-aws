"""Shared backend utilities, configuration, errors, RBAC, and A<->B contracts."""

from backend.common.config import Settings, full_table_name, get_settings
from backend.common.errors import (
    AppError,
    CompanyNotVerifiedError,
    FlashSaleSoldOutError,
    ForbiddenError,
    IdempotencyConflictError,
    InsufficientWalletBalanceError,
    MoqViolationError,
    NotFoundError,
    OptimisticLockConflictError,
    ShopNotActiveError,
    UnauthorizedError,
    ValidationError,
    VoucherInvalidError,
    WalletConflictError,
)

__all__ = [
    "Settings",
    "get_settings",
    "full_table_name",
    "AppError",
    "UnauthorizedError",
    "ForbiddenError",
    "CompanyNotVerifiedError",
    "NotFoundError",
    "OptimisticLockConflictError",
    "WalletConflictError",
    "IdempotencyConflictError",
    "ValidationError",
    "MoqViolationError",
    "ShopNotActiveError",
    "VoucherInvalidError",
    "FlashSaleSoldOutError",
    "InsufficientWalletBalanceError",
]
