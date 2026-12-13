"""
Comprehensive Unit & Concurrency Tests for Person A's Checkout Saga (Step 1-3).
Run directly with:
    python -m unittest discover -s tests/unit -v
"""

from __future__ import annotations

import json
import unittest
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from backend.common.db import get_db
from backend.database.seed import seed_all
from backend.saga.orchestrator import (
    EVENTBRIDGE_OUTBOX,
    resume_after_vietqr_confirm,
    start_checkout_saga,
)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent


class TestCheckoutSaga(unittest.TestCase):
    def setUp(self) -> None:
        self.db = get_db()
        seed_all(self.db, reset=True)
        EVENTBRIDGE_OUTBOX.clear()

    def _stock(self, shop_id: str, sku_code: str, wh: str = "WH-HCM") -> dict:
        item = self.db.get_item(
            "Inventory_Stock",
            {"pk": f"SKU#{shop_id}#{sku_code}", "sk": f"WAREHOUSE#{wh}"},
        )
        assert item is not None
        return item

    def test_01_asl_json_structure_valid(self) -> None:
        asl_path = ROOT_DIR / "aws" / "statemachine" / "checkout_saga.asl.json"
        data = json.loads(asl_path.read_text(encoding="utf-8"))
        self.assertEqual(data["StartAt"], "ValidateOrderInput")
        states = data["States"]
        for required in [
            "ValidateOrderInput",
            "CreatePendingOrder",
            "HoldInventoryItems",
            "WaitOnlinePayment",
            "ProcessPaymentOrCredit",
            "CreateShipmentOrders",
            "ConfirmOrderAndNotify",
            "RefundOrUnlockCredit",
            "ReleaseInventoryHold",
            "CancelOrder",
            "MarkManualRecovery",
        ]:
            self.assertIn(required, states)
        # Verify every Catch preserves context via ResultPath
        for name, st in states.items():
            for catch_rule in st.get("Catch", []):
                self.assertIn("ResultPath", catch_rule, f"State {name} Catch missing ResultPath")

    def test_02_scenario_1_happy_path_vietqr_3_shops(self) -> None:
        items = [
            {"skuCode": "A4-DD70", "qty": 60},
            {"skuCode": "TONER-HP78A", "qty": 2},
            {"skuCode": "CHAIR-ERGO", "qty": 3},
        ]
        res = start_checkout_saga(
            company_id="COMP-002",
            user_id="u-bm-req",
            items=items,
            payment_method="VIETQR",
            shipping_address="45 Nguyễn Hữu Cảnh, Bình Thạnh, TP.HCM",
            idempotency_key="KEY-SCENARIO-1",
            db=self.db,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["orderStatus"], "AWAITING_PAYMENT")
        self.assertEqual(res["grandTotal"], 31486400)
        self.assertIn("9344566957", res["vietqr"]["vietqrUrl"])

        # Inventory must be held while waiting for VietQR transfer
        self.assertEqual(self._stock("SHOP-ANPHAT", "A4-DD70")["available_qty"], 440)
        self.assertEqual(self._stock("SHOP-ANPHAT", "A4-DD70")["locked_qty"], 60)
        self.assertEqual(self._stock("SHOP-MINHLONG", "TONER-HP78A")["available_qty"], 3)
        self.assertEqual(self._stock("SHOP-HOANGGIA", "CHAIR-ERGO")["available_qty"], 57)

        # Customer confirms bank transfer -> resume T4 -> T5
        confirmed = resume_after_vietqr_confirm(res["orderId"], gateway_ref="VCB-999888", db=self.db)
        self.assertTrue(confirmed["ok"])
        self.assertEqual(confirmed["orderStatus"], "CONFIRMED")
        self.assertEqual(len(confirmed["shipmentIds"]), 3)
        self.assertEqual(confirmed["notificationsSent"], 3)

        # Locked inventory committed -> locked_qty back to 0, available_qty stays deducted
        self.assertEqual(self._stock("SHOP-ANPHAT", "A4-DD70")["locked_qty"], 0)
        self.assertEqual(self._stock("SHOP-MINHLONG", "TONER-HP78A")["locked_qty"], 0)
        self.assertEqual(self._stock("SHOP-HOANGGIA", "CHAIR-ERGO")["locked_qty"], 0)

        # All 3 shops received unread bell notifications
        for shop_id in ("SHOP-ANPHAT", "SHOP-MINHLONG", "SHOP-HOANGGIA"):
            notifs = self.db.query("Shop_Notifications", pk=f"SHOP#{shop_id}", sk_prefix="NOTIF#")
            self.assertEqual(len(notifs), 1)
            self.assertFalse(notifs[0]["is_read"])

        # EventBridge event emitted
        self.assertEqual(len(EVENTBRIDGE_OUTBOX), 1)
        self.assertEqual(EVENTBRIDGE_OUTBOX[0]["detailType"], "officehub.order.confirmed")

    def test_03_scenario_2a_payment_fail_rollback_c2_c1(self) -> None:
        items = [
            {"skuCode": "A4-DD70", "qty": 60},
            {"skuCode": "TONER-HP78A", "qty": 2},
            {"skuCode": "CHAIR-ERGO", "qty": 3},
        ]
        res = start_checkout_saga(
            company_id="COMP-001",
            items=items,
            payment_method="NET30",
            fault_injection={"PAYMENT_FAIL": True},
            db=self.db,
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["orderStatus"], "CANCELLED_COMPENSATED")
        self.assertEqual(res["compensatedSteps"], ["C2", "C1"])

        # All 3 shops inventory restored to original values
        self.assertEqual(self._stock("SHOP-ANPHAT", "A4-DD70")["available_qty"], 500)
        self.assertEqual(self._stock("SHOP-ANPHAT", "A4-DD70")["locked_qty"], 0)
        self.assertEqual(self._stock("SHOP-MINHLONG", "TONER-HP78A")["available_qty"], 5)
        self.assertEqual(self._stock("SHOP-HOANGGIA", "CHAIR-ERGO")["available_qty"], 60)

    def test_04_scenario_2b_shipping_fail_rollback_c3_c2_c1(self) -> None:
        items = [
            {"skuCode": "A4-DD70", "qty": 10},
            {"skuCode": "TONER-HP78A", "qty": 2},
        ]
        res = start_checkout_saga(
            company_id="COMP-001",
            items=items,
            payment_method="NET30",
            fault_injection={"SHIPPING_FAIL": True},
            db=self.db,
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["orderStatus"], "CANCELLED_COMPENSATED")
        self.assertEqual(res["compensatedSteps"], ["C3", "C2", "C1"])

        # Net-30 credit unlocked back to 0
        comp = self.db.get_item("B2B_Companies", {"pk": "COMP#COMP-001", "sk": "PROFILE"})
        self.assertEqual(comp["locked_credit"], 0)
        self.assertEqual(comp["used_credit"], 0)

        # Inventory restored
        self.assertEqual(self._stock("SHOP-ANPHAT", "A4-DD70")["available_qty"], 500)
        self.assertEqual(self._stock("SHOP-MINHLONG", "TONER-HP78A")["available_qty"], 5)

    def test_05_scenario_3_idempotency_triple_click(self) -> None:
        items = [{"skuCode": "TONER-HP78A", "qty": 2}]
        r1 = start_checkout_saga(
            company_id="COMP-001",
            items=items,
            payment_method="NET30",
            idempotency_key="IDEM-TRIPLE-CLICK",
            db=self.db,
        )
        r2 = start_checkout_saga(
            company_id="COMP-001",
            items=items,
            payment_method="NET30",
            idempotency_key="IDEM-TRIPLE-CLICK",
            db=self.db,
        )
        r3 = start_checkout_saga(
            company_id="COMP-001",
            items=items,
            payment_method="NET30",
            idempotency_key="IDEM-TRIPLE-CLICK",
            db=self.db,
        )
        self.assertEqual(r1["orderId"], r2["orderId"])
        self.assertEqual(r1["orderId"], r3["orderId"])
        self.assertTrue(r2.get("idempotentReplay"))
        self.assertTrue(r3.get("idempotentReplay"))
        # Inventory deducted ONCE only: 5 - 2 = 3
        self.assertEqual(self._stock("SHOP-MINHLONG", "TONER-HP78A")["available_qty"], 3)

    def test_06_scenario_4_concurrency_20_threads_5_toners(self) -> None:
        """20 concurrent buyers each ordering 2 TONER-HP78A (stock = 5) -> exactly 2 succeed, stock = 1, never negative."""

        def _buy(idx: int) -> dict:
            return start_checkout_saga(
                company_id="COMP-001",
                user_id=f"u-concurrent-{idx}",
                items=[{"skuCode": "TONER-HP78A", "qty": 2}],
                payment_method="NET30",
                idempotency_key=f"CONC-KEY-{idx}",
                db=self.db,
            )

        results = []
        with ThreadPoolExecutor(max_workers=20) as pool:
            futures = [pool.submit(_buy, i) for i in range(20)]
            for fut in as_completed(futures):
                results.append(fut.result())

        succeeded = [r for r in results if r["ok"] and r["orderStatus"] == "CONFIRMED"]
        failed = [r for r in results if not r["ok"]]

        self.assertEqual(len(succeeded), 2, f"Expected exactly 2 confirmed orders, got {len(succeeded)}")
        self.assertEqual(len(failed), 18)

        final_stock = self._stock("SHOP-MINHLONG", "TONER-HP78A")
        self.assertEqual(final_stock["available_qty"], 1)
        self.assertEqual(final_stock["locked_qty"], 0)
        self.assertGreaterEqual(final_stock["available_qty"], 0)

    def test_07_kyb_pending_company_blocked_at_t0(self) -> None:
        res = start_checkout_saga(
            company_id="COMP-003",
            items=[{"skuCode": "A4-DD70", "qty": 5}],
            payment_method="VIETQR",
            db=self.db,
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["orderStatus"], "VALIDATION_FAILED")
        self.assertEqual(res["error"]["Error"], "CompanySuspendedError")


if __name__ == "__main__":
    unittest.main(verbosity=2)
