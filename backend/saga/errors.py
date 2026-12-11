"""
Typed Saga domain errors matching ErrorEquals in aws/statemachine/checkout_saga.asl.json.
"""

from __future__ import annotations

from typing import Any, Dict, Optional


class SagaError(Exception):
    """Base Saga error with explicit ASL error code."""

    error_code: str = "SagaError"

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "Error": self.error_code,
            "Cause": self.message,
            "Details": self.details,
        }


class ValidationError(SagaError):
    error_code = "ValidationError"


class CompanySuspendedError(SagaError):
    error_code = "CompanySuspendedError"


class SagaOutOfStockError(SagaError):
    error_code = "OutOfStockError"


class SagaOptimisticLockConflict(SagaError):
    error_code = "OptimisticLockConflict"


class CreditLimitExceededError(SagaError):
    error_code = "CreditLimitExceededError"


class PaymentDeclinedError(SagaError):
    error_code = "PaymentDeclinedError"


class ShippingUnavailableError(SagaError):
    error_code = "ShippingUnavailableError"


class SimulatedHoldError(SagaError):
    error_code = "SimulatedHoldError"


class SimulatedPayError(SagaError):
    error_code = "SimulatedPayError"


class SimulatedShipError(SagaError):
    error_code = "SimulatedShipError"


class CompensationError(SagaError):
    error_code = "CompensationError"
