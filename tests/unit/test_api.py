"""
End-to-End REST API Tests covering all 12 Person A endpoints on FastAPI Local Runner.
Run with:
    python -m unittest discover -s tests/unit -v
"""

from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from backend.local_runner import app


class TestPersonARestApis(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def setUp(self) -> None:
        resp = self.client.post("/api/v1/admin/demo/reset")
        self.assertEqual(resp.status_code, 200)

    def test_01_products_hides_suspended_and_resolves_4_tier_price(self) -> None:
        res = self.client.get("/api/v1/products", params={"companyId": "COMP-001"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        # 10 active SKUs only (SUSP-ITEM must be hidden per FR-11)
        self.assertEqual(data["count"], 10)
        sku_map = {p["skuCode"]: p for p in data["products"]}
        self.assertNotIn("SUSP-ITEM", sku_map)
        self.assertEqual(sku_map["PEN-TL027"]["priceSource"], "CONTRACT_PRICE")
        self.assertEqual(sku_map["PEN-TL027"]["resolvedPrice"], 42000)
        self.assertEqual(sku_map["PRN-HP404DN"]["priceSource"], "RFQ_QUOTE")
        self.assertEqual(sku_map["PRN-HP404DN"]["resolvedPrice"], 9200000)

    def test_02_cart_pricing_and_moq_error(self) -> None:
        bad = self.client.post(
            "/api/v1/carts/price",
            json={"companyId": "COMP-001", "items": [{"skuCode": "FILE-BIA7", "qty": 25}]},
        )
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(bad.json()["detail"]["code"], "MOQ_VIOLATION")

        susp = self.client.post(
            "/api/v1/carts/price",
            json={"companyId": "COMP-001", "items": [{"skuCode": "SUSP-ITEM", "qty": 1}]},
        )
        self.assertEqual(susp.status_code, 422)
        self.assertEqual(susp.json()["detail"]["code"], "SHOP_NOT_ACTIVE")

        good = self.client.post(
            "/api/v1/carts/price",
            json={
                "companyId": "COMP-001",
                "items": [
                    {"skuCode": "A4-DD70", "qty": 60},
                    {"skuCode": "TONER-HP78A", "qty": 2},
                    {"skuCode": "CHAIR-ERGO", "qty": 3},
                ],
            },
        )
        self.assertEqual(good.status_code, 200)
        body = good.json()
        self.assertEqual(len(body["shopGroups"]), 3)
        self.assertEqual(body["grandTotal"], 31486400)

    def test_03_pr_workflow_blocks_requester_above_limit_then_approver_triggers_saga(self) -> None:
        items = [
            {"skuCode": "A4-DD70", "qty": 60},
            {"skuCode": "TONER-HP78A", "qty": 2},
        ]
        # u-sv-req has auto_approve_limit = 5,000,000 -> direct checkout must return 409 REQUIRES_PR_APPROVAL
        blocked = self.client.post(
            "/api/v1/orders/checkout",
            json={
                "companyId": "COMP-001",
                "userId": "u-sv-req",
                "items": items,
                "paymentMethod": "NET30",
            },
            headers={"Idempotency-Key": "KEY-PR-DIRECT"},
        )
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.json()["detail"]["code"], "REQUIRES_PR_APPROVAL")

        # Create PR
        pr_res = self.client.post(
            "/api/v1/purchase-requests",
            json={
                "companyId": "COMP-001",
                "requesterUserId": "u-sv-req",
                "items": items,
                "paymentMethod": "NET30",
                "note": "Mua văn phòng phẩm tháng 12",
            },
        )
        self.assertEqual(pr_res.status_code, 200)
        pr_id = pr_res.json()["purchaseRequest"]["pr_id"]

        # Requester cannot self-approve
        forbidden = self.client.post(
            f"/api/v1/purchase-requests/{pr_id}/approve",
            json={"approverUserId": "u-sv-req"},
        )
        self.assertEqual(forbidden.status_code, 403)

        # Approver approves -> automatically runs Saga to CONFIRMED
        approved = self.client.post(
            f"/api/v1/purchase-requests/{pr_id}/approve",
            json={"approverUserId": "u-sv-appr", "comment": "Đồng ý cấp ngân sách"},
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["purchaseRequest"]["status"], "APPROVED")
        self.assertEqual(approved.json()["sagaResult"]["orderStatus"], "CONFIRMED")

    def test_04_full_vietqr_to_bell_to_deliver_invoice_and_settlement(self) -> None:
        # 1. Checkout 3 shops via VIETQR (bypassPrCheck for COMP-002 demo)
        checkout = self.client.post(
            "/api/v1/orders/checkout",
            json={
                "companyId": "COMP-002",
                "userId": "u-bm-req",
                "items": [
                    {"skuCode": "A4-DD70", "qty": 60},
                    {"skuCode": "TONER-HP78A", "qty": 2},
                    {"skuCode": "CHAIR-ERGO", "qty": 3},
                ],
                "paymentMethod": "VIETQR",
                "shippingAddress": "45 Nguyễn Hữu Cảnh, TP.HCM",
                "bypassPrCheck": True,
            },
            headers={"Idempotency-Key": "KEY-E2E-VIETQR"},
        )
        self.assertEqual(checkout.status_code, 200)
        order_id = checkout.json()["orderId"]
        self.assertEqual(checkout.json()["orderStatus"], "AWAITING_PAYMENT")

        # 2. Fetch VietQR endpoint
        qr = self.client.get(f"/api/v1/orders/{order_id}/vietqr")
        self.assertEqual(qr.status_code, 200)
        self.assertEqual(qr.json()["amount"], 31486400)
        self.assertEqual(qr.json()["accountNo"], "9344566957")

        # 3. Confirm bank transfer -> T4 + T5
        conf = self.client.post(
            f"/api/v1/orders/{order_id}/confirm-transfer",
            json={"gatewayRef": "VCB-E2E-001"},
        )
        self.assertEqual(conf.status_code, 200)
        self.assertEqual(conf.json()["orderStatus"], "CONFIRMED")

        # 4. Saga Inspector trace endpoint
        trace = self.client.get(f"/api/v1/sagas/{order_id}/trace")
        self.assertEqual(trace.status_code, 200)
        self.assertGreaterEqual(trace.json()["stepCount"], 7)

        # 5. Shop An Phat bell notification
        notifs = self.client.get("/api/v1/shops/SHOP-ANPHAT/notifications")
        self.assertEqual(notifs.status_code, 200)
        self.assertEqual(notifs.json()["unreadCount"], 1)

        # 6. Shop An Phat updates shipment PACKING -> IN_TRANSIT -> DELIVERED
        ships = self.client.get("/api/v1/shops/SHOP-ANPHAT/shipments").json()["shipments"]
        self.assertEqual(len(ships), 1)
        ship_id = ships[0]["shipment_id"]

        transit = self.client.patch(
            f"/api/v1/shops/SHOP-ANPHAT/shipments/{ship_id}/status",
            json={"status": "IN_TRANSIT"},
        )
        self.assertEqual(transit.status_code, 200)
        self.assertEqual(transit.json()["shipment"]["status"], "IN_TRANSIT")

        delivered = self.client.post(
            f"/api/v1/shops/SHOP-ANPHAT/shipments/{ship_id}/deliver",
            json={"receiverName": "Anh Nam - Kho Bình Minh"},
        )
        self.assertEqual(delivered.status_code, 200)
        body = delivered.json()
        self.assertTrue(body["invoice"]["invoiceNumber"].startswith("HD-ANPHAT-"))
        # Subtotal of 60 A4 = 17,424,000 -> 5% commission = 871,200; total = 19,166,400 -> net = 18,295,200
        self.assertEqual(body["settlement"]["commission_fee"], 871200)
        self.assertEqual(body["settlement"]["net_payout"], 18295200)

        # 7. Shop An Phat settlement ledger endpoint
        stl = self.client.get("/api/v1/shops/SHOP-ANPHAT/settlements")
        self.assertEqual(stl.status_code, 200)
        self.assertGreaterEqual(stl.json()["summary"]["totalNetPayout"], 18295200)
        self.assertTrue(any(s.get("order_id") == order_id for s in stl.json()["settlements"]))

    def test_05_fault_injection_api_triggers_saga_rollback(self) -> None:
        self.client.post(
            "/api/v1/admin/demo/fault-injection",
            json={"faultType": "PAYMENT_FAIL", "enabled": True},
        )
        res = self.client.post(
            "/api/v1/orders/checkout",
            json={
                "companyId": "COMP-001",
                "userId": "u-sv-appr",
                "items": [{"skuCode": "TONER-HP78A", "qty": 2}],
                "paymentMethod": "NET30",
            },
            headers={"Idempotency-Key": "KEY-FAULT-PAY"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["ok"])
        self.assertEqual(res.json()["orderStatus"], "CANCELLED_COMPENSATED")

        # Verify stock restored to 5
        prod = self.client.get("/api/v1/products/TONER-HP78A").json()
        self.assertEqual(prod["availableQty"], 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
