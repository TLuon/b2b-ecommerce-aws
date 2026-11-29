# 06 — Hướng dẫn cài đặt (Setup)

Làm tuần tự từng bước, kiểm tra xong bước nào mới sang bước tiếp theo.

## 0. Yêu cầu trước khi bắt đầu

| Công cụ | Ghi chú |
|---|---|
| Tài khoản AWS mới | Dùng Free Tier và tín dụng $200 |
| AWS CLI v2 | `aws --version` |
| AWS SAM CLI (khuyến nghị) | Dùng để triển khai bằng Infrastructure as Code |
| Python 3.12 hoặc Node.js 20 | Chọn một ngôn ngữ cho Lambda |
| k6 hoặc Postman | Chạy kịch bản tải |
| Git | Quản lý mã nguồn |

## 1. Bảo mật tài khoản AWS (làm đầu tiên)

1. Bật **MFA** cho tài khoản Root.
2. Tạo IAM Identity Center user hoặc IAM user quyền hạn chế để làm việc hằng ngày. **Không** tạo Access Key quyền Administrator.
3. Vào **AWS Budgets**, tạo budget 10 USD/tháng, cảnh báo qua email ở 50% và 80%.
4. Chọn region `ap-southeast-1` cho toàn bộ tài nguyên.
5. Cấu hình CLI:

```bash
aws configure sso          # hoặc aws configure
aws sts get-caller-identity
export AWS_REGION=ap-southeast-1
```

## 2. Cấu trúc thư mục mã nguồn

```
officehub/
├── template.yaml              # SAM: bảng, Lambda, SFN, API, Cognito, SQS, SNS
├── statemachine/
│   └── checkout_saga.asl.json # Định nghĩa ASL cho Step Functions
├── src/
│   ├── api/                   # products, rfq, kyb, orders, trace, admin, shops, notifications, reviews, tickets, ai
│   ├── saga/                  # validate, create_order, hold, payment, shipment, confirm, c1, c2, c3
│   ├── webhook/               # payment_webhook (VietQR / Sandbox)
│   ├── jobs/                  # reconcile_holds
│   └── common/                # pricing.py, moq.py, logging.py, authz.py, errors.py, vietqr.py
├── seed/seed.py               # Nạp dữ liệu mẫu 3 shop, SKU, combo AI, tài khoản
├── web/                       # Frontend SPA (12 màn hình, Role Switcher, VietQR, Chuông báo)
├── server/                    # Local Runner (chạy thử nghiệm offline trước khi deploy AWS)
└── tests/                     # k6, postman, unit & integration tests
```

## 3. Amazon Cognito

1. Tạo **User Pool** `officehub-users` (đăng nhập bằng email).
2. Tạo **App client** không có secret (cho SPA), bật luồng `USER_PASSWORD_AUTH` hoặc dùng Hosted UI.
3. Tạo các **Groups**: `REQUESTER`, `APPROVER`, `ACCOUNTANT`, `COMP_ADMIN`, `SHOP_OWNER`, `PLATFORM_ADMIN`.
4. Tạo 1 user mỗi vai trò để test (xem `07-seed-data.md`).
5. Ghi lại `UserPoolId`, `ClientId`, issuer URL để cấu hình JWT Authorizer.

Lưu ý: `companyId` và `shopId` **không** lấy từ token do client gửi. Lambda tra `cognito_sub` trong `B2B_Users` (GSI1) để suy ra `companyId`, `role`, `shop_id`.

## 4. DynamoDB — 15 bảng

Dùng chế độ **On-demand** hoặc Provisioned 1–5 RCU/WCU để nằm trong Always Free.

Ví dụ tạo bảng `Inventory_Stock` bằng CLI:

```bash
aws dynamodb create-table \
  --table-name Inventory_Stock \
  --attribute-definitions AttributeName=pk,AttributeType=S AttributeName=sk,AttributeType=S \
  --key-schema AttributeName=pk,KeyType=HASH AttributeName=sk,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST
```

Bật TTL cho 2 bảng:

```bash
aws dynamodb update-time-to-live --table-name Inventory_Reservations \
  --time-to-live-specification "Enabled=true,AttributeName=expires_at"

aws dynamodb update-time-to-live --table-name Idempotency_Records \
  --time-to-live-specification "Enabled=true,AttributeName=expiration"
```

Bảng `Idempotency_Records` dùng khóa `id` (HASH) và `sort_key` (RANGE) theo chuẩn Powertools.

Danh sách bảng và GSI xem `docs/02-erd.md` (mục 2). Làm theo checklist:

| Bảng | Đã tạo | GSI | TTL |
|---|---|---|---|
| `B2B_Companies` | ☐ | GSI1 `tax_code` | |
| `B2B_Users` | ☐ | GSI1 `cognito_sub` | |
| `Shops` | ☐ | GSI1 `status` | |
| `Products_Catalog` | ☐ | GSI1 `shop_id`, GSI2 `category_id` | |
| `Contract_Prices` | ☐ | | |
| `RFQ_Quotes` | ☐ | GSI1 `shop_id#status` | |
| `B2B_Orders` | ☐ | GSI1 `COMP#id` + `created_at` | |
| `B2B_Order_Items` | ☐ | | |
| `B2B_Shipments_Invoices` | ☐ | GSI1 `shop_id` + `created_at` | |
| `Shop_Settlements` | ☐ | GSI1 `status` | |
| `Inventory_Stock` | ☐ | | |
| `Inventory_Reservations` | ☐ | GSI1 `status#expires_at` | `expires_at` |
| `Payment_Transactions` | ☐ | GSI1 `company_id#status` | |
| `Saga_Execution_Logs` | ☐ | GSI1 `ORDER#orderId` | |
| `Idempotency_Records` | ☐ | | `expiration` |
| `Shop_Notifications` | ☐ | GSI1 `is_read#created_at` | |
| `Support_Tickets` | ☐ | GSI1 `shop_id#status`, GSI2 `company_id` | |
| `Customer_Behavior_Events` | ☐ | GSI1 `event_type#created_at` | `ttl_retention` |
| `B2B_Tenders` | ☐ | GSI1 `status#deadline` | |
| `Platform_Vouchers` | ☐ | GSI1 `status#valid_until` | |
| `Shop_Vouchers` | ☐ | GSI1 `status` | |
| `Customer_Wallets` | ☐ | | |
| `Chat_Messages` | ☐ | GSI1 `is_read#created_at` | |

## 5. Lambda

1. Thêm **Powertools for AWS Lambda** (Lambda Layer chính thức hoặc đóng gói cùng code).
2. Tạo các hàm theo thư mục `src/` (mỗi hàm một IAM role riêng, quyền tối thiểu).
3. Biến môi trường chung:

| Biến | Ví dụ |
|---|---|
| `TABLE_PREFIX` | `oh-dev-` |
| `DEMO_MODE` | `true` (chỉ môi trường demo) |
| `HOLD_TTL_SECONDS` | `900` |
| `STATE_MACHINE_ARN` | ARN của `CheckoutSaga` |
| `PAYMENT_WEBHOOK_SECRET` | Lưu ở SSM Parameter Store, không viết thẳng vào code |
| `LOG_LEVEL` | `INFO` |

4. Log theo JSON có `sagaId`, `orderId` (Powertools Logger).
5. Timeout gợi ý: các hàm Saga 10–15 giây, bộ nhớ 256 MB.

## 6. SQS và SNS

```bash
aws sqs create-queue --queue-name officehub-recovery-dlq
aws sqs create-queue --queue-name officehub-notify-dlq
aws sns create-topic --name officehub-alerts
aws sns subscribe --topic-arn <ARN> --protocol email --notification-endpoint you@example.com
```

Xác nhận email đăng ký SNS trong hộp thư.

## 7. Step Functions

1. Tạo state machine **Standard** tên `CheckoutSaga` từ file `statemachine/checkout_saga.asl.json`.
2. Thay các placeholder `${...}` bằng ARN Lambda và URL SQS thật.
3. Gán IAM role cho phép `lambda:InvokeFunction` và `sqs:SendMessage`.
4. Bật **logging** mức `ERROR` về CloudWatch Logs.
5. Chạy thử trong Console với input mẫu (xem `08-test-plan.md`) và xem sơ đồ trực quan.

## 8. API Gateway (HTTP API)

1. Tạo HTTP API `officehub-api`.
2. Thêm **JWT Authorizer** trỏ tới issuer của Cognito User Pool, audience là `ClientId`.
3. Gắn các route trong `docs/04-api-spec.md`. Route `/webhooks/payment` **không** dùng authorizer (xác thực bằng chữ ký HMAC).
4. Bật CORS cho domain CloudFront.
5. Bật access log về CloudWatch.

Ghi chú chi phí: API Gateway trên tài khoản tạo sau 15/07/2025 trừ vào tín dụng $200. Lambda Function URL rẻ hơn nhưng **không** có JWT Authorizer của Cognito, nên chỉ dùng cho endpoint thử nghiệm đơn giản.

## 9. Frontend (S3 + CloudFront)

1. Tạo bucket S3 riêng tư, **chặn toàn bộ public access**.
2. Tạo distribution CloudFront với **Origin Access Control** trỏ tới bucket.
3. Đặt `index.html` làm default root object và xử lý SPA fallback (403/404 thì trả `index.html`).
4. Cấu hình `web/config.js` gồm `API_BASE_URL`, `COGNITO_CLIENT_ID`, `COGNITO_DOMAIN`.
5. Upload:

```bash
aws s3 sync web/ s3://<bucket-name>/ --delete
aws cloudfront create-invalidation --distribution-id <ID> --paths "/*"
```

## 10. CloudWatch

1. **Dashboard** `OfficeHub-Saga` với các metric namespace `AWS/States`: `ExecutionsStarted`, `ExecutionsSucceeded`, `ExecutionsFailed`, `ExecutionsAborted`, `ExecutionsTimedOut`, `ExecutionTime`. Thêm nhóm Lambda: `LambdaFunctionsFailed`, `LambdaFunctionRunTime`, `ExecutionThrottled`.
2. **Alarm 1:** `ExecutionsFailed >= 1` trong 5 phút, gửi SNS.
3. **Alarm 2:** `LambdaFunctionRunTime` vượt ngưỡng (ví dụ trung bình > 5.000 ms), gửi SNS.
4. Tạo một truy vết sẵn trong **Logs Insights** (xem mẫu ở `05-saga-asl.md`).

Giữ trong hạn mức miễn phí: tối đa 3 dashboard, 10 alarm, 5 GB logs.

## 11. Nạp dữ liệu mẫu

```bash
cd seed
python seed.py --prefix oh-dev- --region ap-southeast-1
```

`seed.py` đọc dữ liệu trong `07-seed-data.md` và ghi vào các bảng. Sau khi chạy:

- Có 3 shop `ACTIVE`, 10 SKU, tồn kho đầy đủ.
- Có 3 công ty mua (2 `VERIFIED`, 1 `PENDING_KYB`) và các user theo vai trò.

## 12. Kiểm tra nhanh sau cài đặt (smoke test)

| # | Bước | Kỳ vọng |
|---|---|---|
| 1 | Đăng nhập bằng user `REQUESTER` công ty 1 | Nhận được JWT |
| 2 | `GET /products` | Thấy sản phẩm của cả 3 shop, có `resolvedPrice` |
| 3 | `POST /orders/checkout` (Net-30, 1 SKU) | `202` và có `executionArn` |
| 4 | Mở Step Functions Console | Execution `Succeeded` |
| 5 | `GET /sagas/{orderId}/trace` | Đủ 6 bước `SUCCEEDED` |
| 6 | Gửi lại cùng `Idempotency-Key` | Trả kết quả cũ, không có execution mới |

## 13. Dọn dẹp để tránh phát sinh phí

```bash
sam delete --stack-name officehub     # nếu dùng SAM
aws s3 rm s3://<bucket-name> --recursive
```

Kiểm tra lại Console: Lambda, DynamoDB, API Gateway, CloudFront, Step Functions, SQS, SNS, CloudWatch Log groups. Đặt thời hạn lưu log (retention) 7–14 ngày để tránh tốn dung lượng.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
|---|---|---|
| `401` từ API | Sai issuer hoặc audience trong Authorizer | Đối chiếu `UserPoolId`, `ClientId` |
| `AccessDeniedException` ở Lambda | IAM role thiếu quyền bảng/GSI | Thêm `dynamodb:*` cho bảng và `/index/*` |
| Saga lỗi mà mất `orderId` ở bước bù trừ | `Catch` thiếu `ResultPath: "$.error"` | Sửa ASL theo `05-saga-asl.md` |
| Phiếu giữ hàng không biến mất | TTL xóa trễ | Bình thường; luôn lọc `expires_at > now` và dùng job đối soát |
| `expires_at` không có tác dụng | Dùng mili-giây thay vì giây | Dùng Unix epoch **giây** |
| Webhook bị xử lý hai lần | Chưa lọc trùng | Dùng idempotency theo `gatewayRef` |
| Tồn kho âm | Thiếu `ConditionExpression` | Thêm `available_qty >= :q AND version = :ver` |
