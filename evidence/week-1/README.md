# Minh Chứng Thực Hiện Tuần 1 — Nhóm OfficeHub B2B (Serverless)

- **Đề tài:** Shopping Cart and Payment Using the Saga Pattern with Step Functions (with Transaction Compensation)
- **Thành viên:**
  - **Châu Minh Phát (MSSV: 24110294)** — Core Marketplace & Saga Transactions (Nhánh `feat/person-a`)
  - **Trần Thanh Luôn (MSSV: 24110280)** — Ecosystem, Contracts, Redis, AI & Admin (Nhánh `feat/person-b`)

## 1. Hình ảnh minh chứng

| Tệp ảnh | Nội dung |
|---|---|
| [01-architecture.png](01-architecture.png) | Sơ đồ kiến trúc tổng thể AWS Serverless & Saga Pattern |
| [02-step-functions-design.png](02-step-functions-design.png) | Sơ đồ State Machine `CheckoutSaga` (6 bước thuận T0–T5, 3 bước bù trừ C3–C1, SQS DLQ) |
| [03-dynamodb.png](03-dynamodb.png) | Thiết kế 12 bảng DynamoDB lõi (PK/SK, Optimistic Lock `version`, TTL) |
| [04-saga-source.png](04-saga-source.png) | Cấu trúc mã nguồn thực tế trong `backend/saga/` và `aws/statemachine/` |
| [05-retry-catch.png](05-retry-catch.png) | Đoạn ASL thật minh chứng `Retry` (Full Jitter) & `Catch` (`ResultPath: "$.error"`) |
| [06-sqs-dlq.png](06-sqs-dlq.png) | Cơ chế `MANUAL_RECOVERY_REQUIRED` và đẩy thông báo vào Amazon SQS DLQ |
| [07-unit-test.png](07-unit-test.png) | Kết quả chạy Seed Data & Saga Unit/Concurrency Tests (7/7 PASS) |
| [08-git-commits.png](08-git-commits.png) | Lịch sử commit Tuần 1 thực tế trên `feat/person-a` và `feat/person-b` |

## 2. Tài liệu & Log chi tiết
- [architecture-and-saga.md](architecture-and-saga.md) — Sơ đồ Mermaid tương tác trên GitHub
- [git-commits-week1.txt](git-commits-week1.txt) — Log commit đầy đủ Tuần 1
- [saga-test-log.txt](saga-test-log.txt) — Log chạy test chi tiết
