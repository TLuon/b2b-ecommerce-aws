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

## 2. Minh chứng kiểm thử tích hợp A + B & Lịch sử Git (`dev`)

| Tệp | Nội dung |
|---|---|
| [01-pytest-66-passed.png](01-pytest-66-passed.png) | Kết quả chạy kiểm thử tích hợp trên nhánh `dev` (**66/66 tests PASSED**) |
| [02-git-commits-week2.png](02-git-commits-week2.png) | Lịch sử commit Tuần 2 của Phát (`feat/person-a`), Luôn (`feat/person-b`) và ghép `dev` |
| [pytest-dev-66-passed.txt](pytest-dev-66-passed.txt) | Log chi tiết 66 bài test (Saga, API, Contracts C1–C4, Admin, AI Copilot, Athena SQL) |
| [git-commits-week2.txt](git-commits-week2.txt) | Log git chi tiết các commit Tuần 2 |
