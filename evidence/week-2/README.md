# Minh Chứng Thực Hiện Tuần 2 — Nhóm OfficeHub B2B (Serverless)

- **Đề tài:** Shopping Cart and Payment Using the Saga Pattern with Step Functions (with Transaction Compensation)
- **Tài khoản AWS thực hành:** Account `191950884909` (`us-east-1`, `24110294@student.hcmute.edu.vn`)
- **Thành viên:**
  - **Châu Minh Phát (MSSV: 24110294)** — Nhánh `feat/person-a`
  - **Trần Thanh Luôn (MSSV: 24110280)** — Nhánh `feat/person-b` & ghép nhánh `dev`

## 1. Minh chứng trên AWS Console thật (`us-east-1`)

| Tệp ảnh | Nội dung |
|---|---|
| [03-aws-dynamodb-17-tables.png](03-aws-dynamodb-17-tables.png) | Danh sách `17` bảng DynamoDB `oh-dev-*` đang `Active` trên AWS |
| [04-aws-lambda-9-functions.png](04-aws-lambda-9-functions.png) | `9` hàm AWS Lambda `oh-dev-saga-*` (`Python 3.12`) |
| [05-aws-sqs-dlq.png](05-aws-sqs-dlq.png) | `2` hàng đợi Amazon SQS DLQ (`officehub-saga-recovery-dlq`, `officehub-notify-dlq`) |
| [06-aws-step-functions-graph.png](06-aws-step-functions-graph.png) | Đồ thị AWS Step Functions `OfficeHub-CheckoutSaga` (`Succeeded`, execution `9ea45b36-...`) |
| [07-aws-dynamodb-orders-items.png](07-aws-dynamodb-orders-items.png) | Dữ liệu đơn hàng `ORD-AWS-TEST-001` (`CONFIRMED`) trong bảng `oh-dev-B2B_Orders` |
| [08-aws-dynamodb-inventory-items.png](08-aws-dynamodb-inventory-items.png) | Dữ liệu tồn kho & cột `version` (Optimistic Locking) trong `oh-dev-Inventory_Stock` |
| [09-aws-dynamodb-saga-logs.png](09-aws-dynamodb-saga-logs.png) | Log từng bước thực thi Saga trong `oh-dev-Saga_Execution_Logs` |
| [10-aws-step-functions-execution.png](10-aws-step-functions-execution.png) | Execution thứ 2 trên `OfficeHub-CheckoutSaga` (`2aa10c6d-...`, `Succeeded`) |
| [17-aws-sfn-fail-t2-out-of-stock.png](17-aws-sfn-fail-t2-out-of-stock.png) | **Sự cố 1:** Thất bại giữ hàng `T2 OutOfStockError → C1 CancelOrder → SagaFailed` (`e6443629-...`) |
| [18-aws-sfn-fail-t3-payment.png](18-aws-sfn-fail-t3-payment.png) | **Sự cố 2:** Thất bại thanh toán `T3 PAYMENT_FAIL → C2 ReleaseHold → C1 → SagaFailed` (`415d9b2c-...`) |
| [19-aws-sfn-fail-t4-shipping.png](19-aws-sfn-fail-t4-shipping.png) | **Sự cố 3:** Thất bại tạo giao hàng `T4 SHIPPING_FAIL → C3 Refund/Unlock → C2 → C1 → SagaFailed` (`56bc31b5-...`) |
| [20-aws-sfn-fail-dlq.png](20-aws-sfn-fail-dlq.png) | **Sự cố 4:** Bù trừ `C2` lỗi → `MarkManualRecovery → ManualRecoveryFail` (`b5d8b592-...`) |
| [21-aws-sqs-dlq-message.png](21-aws-sqs-dlq-message.png) | Hàng đợi chết **SQS DLQ** `officehub-saga-recovery-dlq` nhận `1` message (`c7ae2dd7-...`) |
| [22-aws-sqs-dlq-message-body.png](22-aws-sqs-dlq-message-body.png) | Chi tiết payload JSON sự cố `ORD-FAIL-DLQ-004` trong SQS DLQ |

## 2. Minh chứng chạy live Web hợp nhất A + B (Các thao tác Phần A)

| Tệp ảnh | Nội dung |
|---|---|
| [11-web-catalog-3-shops.png](11-web-catalog-3-shops.png) | Danh mục 10 SKU của 3 Shop trên giao diện ghép A + B (`/catalog`) |
| [12-web-multishop-cart.png](12-web-multishop-cart.png) | Giỏ hàng đa shop tự gom 3 Shop (`31.486.400 ₫`, `/cart`) |
| [13-web-vietqr-waiting.png](13-web-vietqr-waiting.png) | Thanh toán VietQR động (Vietcombank) & Saga dừng chờ `T3 WAITING` (`/checkout`) |
| [14-web-saga-confirmed.png](14-web-saga-confirmed.png) | Xác nhận chuyển khoản → Saga chạy tiếp `T4 → T5` (`CONFIRMED`) |
| [15-web-seller-bell-invoice-settlement.png](15-web-seller-bell-invoice-settlement.png) | Cổng Shop: Chuông báo đơn mới 🔔, giao thành công, xuất Hóa đơn GTGT `HD-ANPHAT-2026-0001` & đối soát 5% |
| [16-web-admin-cloud-ops.png](16-web-admin-cloud-ops.png) | Quản trị Sàn — Cloud Ops, Saga Inspector, Chaos Engineering & Athena SQL (`/admin/cloud-ops`) |

## 3. Minh chứng kiểm thử tích hợp A + B & Lịch sử Git (`dev`)

| Tệp | Nội dung |
|---|---|
| [01-pytest-66-passed.png](01-pytest-66-passed.png) | Kết quả chạy kiểm thử tích hợp trên nhánh `dev` (**66/66 tests PASSED**) |
| [02-git-commits-week2.png](02-git-commits-week2.png) | Lịch sử commit Tuần 2 của Phát (`feat/person-a`), Luôn (`feat/person-b`) và ghép `dev` |
| [pytest-dev-66-passed.txt](pytest-dev-66-passed.txt) | Log chi tiết 66 bài test (Saga, API, Contracts C1–C4, Admin, AI Copilot, Athena SQL) |
| [git-commits-week2.txt](git-commits-week2.txt) | Log git chi tiết các commit Tuần 2 |
