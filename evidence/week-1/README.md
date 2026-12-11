# Minh Chứng Thực Hiện Tuần 1 — Nhóm OfficeHub B2B (Serverless)

- **Đề tài:** Shopping Cart and Payment Using the Saga Pattern with Step Functions (with Transaction Compensation)
- **Thành viên:**
  - **Châu Minh Phát (MSSV: 24110294)** — Core Marketplace & Saga Transactions (Nhánh `feat/person-a`)
  - **Trần Thanh Luôn (MSSV: 24110280)** — Ecosystem, Contracts, Redis, AI & Admin (Nhánh `feat/person-b`)

## Danh sách minh chứng Tuần 1

| Tệp | Nội dung |
|---|---|
| [architecture.png](architecture.png) | Sơ đồ kiến trúc AWS Serverless & Saga Pattern (`Step Functions → Lambda → DynamoDB → SQS DLQ`) |
| [git-commits-week1.txt](git-commits-week1.txt) | Lịch sử commit Tuần 1 trên nhánh `feat/person-a` và `feat/person-b` |
| [saga-test-log.txt](saga-test-log.txt) | Log chạy thực tế Seed Data (12 bảng) & Saga Unit/Concurrency Tests (7/7 PASS) |
