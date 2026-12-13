"""Runtime shared state (Chaos Engineering fault injection flags) for Local Runner & APIs."""

from __future__ import annotations

from typing import Dict

FAULT_INJECTION_STATE: Dict[str, bool] = {
    "PAYMENT_FAIL": False,
    "SHIPPING_FAIL": False,
    "HOLD_FAIL": False,
}


def reset_fault_injection() -> None:
    for key in FAULT_INJECTION_STATE:
        FAULT_INJECTION_STATE[key] = False
