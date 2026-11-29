# 06 — Hướng dẫn cài đặt & Thống nhất bộ công nghệ (Setup)

Tài liệu này xác lập chính thức **Bộ công nghệ chuẩn mực (Golden Stack)** và quy trình cài đặt, vận hành dự án theo 2 chế độ: **Chạy thử nghiệm nội bộ (Local Runner)** và **Triển khai Cloud thực tế (AWS SAM Deployment)**.

---

## 1. Thống Nhất Bộ Công Nghệ Chính Thức (Golden Tech Stack)

| Tầng hệ thống | Công nghệ chính thức | Phiên bản & Thư viện chủ đạo | Lý do thống nhất lựa chọn |
|---|---|---|---|
| **Frontend** | **React 18 + Vite** | `react`, `vite`, `tailwindcss`, `lucide-react`, `zustand` | Build SPA tĩnh siêu nhẹ, host vĩnh viễn trên S3 + CloudFront với chi phí $0, giao diện 15 màn hình đẹp như Shopee, quản lý state giỏ hàng đa shop và chuông báo realtime mượt mà. |
| **Backend** | **Python 3.12** | `boto3`, `aws-lambda-powertools`, `pydantic` | Tối ưu hóa số 1 cho AWS Serverless, khởi động lạnh cực nhanh (100–150ms), hỗ trợ native module `@idempotent_function` chống trùng lặp, code ngắn gọn, xử lý AI Copilot mạnh mẽ. |
| **Database** | **Amazon DynamoDB** | NoSQL On-Demand, DynamoDB Streams | Miễn phí vĩnh viễn 25 GB (Always Free Tier), hỗ trợ Optimistic Locking (`version` + `ConditionExpression`) chống âm kho và Time-To-Live (TTL) tự hủy 0 WCU. |
| **Caching** | **Redis** | `redis-py` / Amazon ElastiCache | Cache In-Memory danh mục sản phẩm và quota Flash Sale giờ vàng xử lý phản hồi trong < 2ms. |
| **Điều phối Saga**| **AWS Step Functions** | Standard Workflow (JSON ASL) | Điều phối 6 bước thuận T0 $\rightarrow$ T5 và 3 bước bù trừ C3 $\rightarrow$ C1, trực quan hóa đồ thị khi demo chấm điểm. |
| **Event-Driven** | **Amazon EventBridge** | Custom Event Bus (`officehub-events`) | Phân tách rời rạc các service (chuông báo, email SNS, CDP, Data Lake) khi có sự kiện `order.confirmed`. |
| **Data Lake** | **S3 + Athena SQL** | Parquet, Amazon Athena Serverless | Lưu trữ dữ liệu giao dịch lớn dài hạn và chạy câu lệnh SQL phân tích trực tiếp trên S3. |
| **An ninh (Sec)** | **AWS WAF + KMS** | AWS WAF, AWS KMS, Secrets Manager | Chống DDoS, Rate Limiting chặn bot cào dữ liệu, mã hóa tĩnh dữ liệu tài chính. |
| **Phục hồi (Ops)**| **SQS DLQ + SNS** | Amazon SQS, Amazon SNS, CloudWatch | Hàng đợi chết cho lỗi bù trừ `MANUAL_RECOVERY_REQUIRED` và email cảnh báo tức thì. |
| **Hạ tầng (IaC)** | **AWS SAM CLI** | CloudFormation YAML (`template.yaml`) | Định nghĩa 100% hạ tầng bằng code, triển khai bằng 1 câu lệnh duy nhất. |

---

## 2. Cấu Trúc Thư Mục Mã Nguồn Hợp Nhất

```
b2b-ecommerce-aws/
├── template.yaml                  # AWS SAM: Định nghĩa 23 bảng DynamoDB, Step Functions, Lambdas, WAF, SQS, SNS
├── .gitignore                     # Chặn file rác, node_modules, cache, .aws-sam
├── README.md                      # Giới thiệu tổng quan và mục lục dự án
├── statemachine/
│   └── checkout_saga.asl.json     # File ASL State Machine của AWS Step Functions
├── src/
│   ├── common/                    # pricing.py, moq.py, authz.py, errors.py, vietqr.py, db.py, logger.py
│   ├── saga/                      # 9 hàm Lambda Saga:
│   │   ├── t0_validate_order.py
│   │   ├── t1_create_pending_order.py
│   │   ├── t2_hold_inventory.py   # TransactWriteItems + Optimistic Lock
│   │   ├── t3_process_payment.py  # VietQR / Net-30 Pivot step
│   │   ├── t4_create_shipments.py # Tách 3 lô giao riêng theo shop
│   │   ├── t5_confirm_notify.py   # CONFIRMED + Bắn sự kiện EventBridge
│   │   ├── c3_refund_or_unlock.py # Mở khóa công nợ / Hoàn tiền ví sàn
│   │   ├── c2_release_hold.py     # Nhả tồn kho 3 shop
│   │   └── c1_cancel_order.py     # Hủy đơn
│   ├── api/                       # REST API handlers:
│   │   ├── products.py, shops.py, cart.py, checkout.py, orders.py
│   │   ├── notifications.py       # Chuông báo Realtime đơn mới
│   │   ├── vouchers.py            # Voucher đa tầng (Sàn + Shop)
│   │   ├── flash_sales.py         # Flash Sale đếm ngược & quota Redis
│   │   ├── wallet.py              # Ví sàn OfficeHub & Hoàn tiền tức thì
│   │   ├── tenders.py             # Đấu thầu ngược B2B (Reverse Auction)
│   │   ├── chat.py                # In-App Chat trực tiếp
│   │   ├── reviews_tickets.py     # Đánh giá 5 sao & Khiếu nại Maker-Checker
│   │   ├── ai_copilot.py          # AI Semantic Search & Procurement Copilot
│   │   └── athena_analytics.py    # Truy vấn SQL Data Lake
│   └── webhook/
│       └── payment_webhook.py     # Webhook xác thực chữ ký số VietQR
├── seed/
│   └── seed.py                    # Script nạp dữ liệu mẫu 3 shop, 10 SKU, Vouchers, Thầu B2B
├── web/                           # Ứng dụng Frontend (React 18 + Vite + Tailwind CSS)
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── src/
│   │   ├── components/            # Header, RoleSwitcher, VietQRModal, ChatBox, BellPopup...
│   │   ├── pages/                 # 15 Màn hình giao diện (Buyer Mall, Seller Center, Admin)
│   │   ├── stores/                # Zustand stores: cartStore, notificationStore, authStore
│   │   └── services/              # API Client kết nối Backend
├── server/
│   └── local_runner.py            # Local Dev Server (mô phỏng DynamoDB & Saga chạy offline)
├── tests/
│   ├── test_saga.py               # Unit test kiểm thử chuỗi Saga T0-T5 và C3-C1
│   ├── test_concurrency.js        # Script k6 bắn 20 request tranh chấp tồn kho
│   └── test_flash_sale.js         # Script k6 bắn 100 request thử tải Flash Sale
└── v.docs/
    ├── plan/                      # 10 file tài liệu kỹ thuật chi tiết
    ├── A/                         # Không gian làm việc riêng của Người A
    └── B/                         # Không gian làm việc riêng của Người B
```

---

## 3. Checklist 23 Bảng Cơ Sở Dữ Liệu DynamoDB

Toàn bộ bảng được cấu hình chế độ **On-Demand (PAY_PER_REQUEST)** để nằm trọn trong hạn mức miễn phí vĩnh viễn (Always Free):

| # | Tên bảng DynamoDB | Khóa chính (PK) | Khóa phân loại (SK) | Chỉ mục GSI | TTL Attribute |
|---|---|---|---|---|---|
| 1 | `oh-dev-B2B_Companies` | `COMP#{companyId}` | `PROFILE` | GSI1: `tax_code` | |
| 2 | `oh-dev-B2B_Users` | `COMP#{companyId}` | `USER#{userId}` | GSI1: `cognito_sub` | |
| 3 | `oh-dev-Shops` | `SHOP#{shopId}` | `PROFILE` | GSI1: `status` | |
| 4 | `oh-dev-Products_Catalog` | `PROD#{productId}` | `SKU#{skuCode}` | GSI1: `shop_id`, GSI2: `category_id` | |
| 5 | `oh-dev-Contract_Prices` | `COMP#{companyId}` | `CONTRACT#{shopId}#{skuCode}` | | |
| 6 | `oh-dev-RFQ_Quotes` | `COMP#{companyId}` | `RFQ#{rfqId}` | GSI1: `shop_id#status` | |
| 7 | `oh-dev-B2B_Tenders` | `TENDER#{tenderId}` | `META` / `BID#{shopId}` | GSI1: `status#deadline` | |
| 8 | `oh-dev-Platform_Vouchers`| `VOUCHER#{code}` | `RULE` | GSI1: `status#valid_until` | |
| 9 | `oh-dev-Shop_Vouchers` | `SHOP#{shopId}` | `VOUCHER#{code}` | GSI1: `status` | |
| 10| `oh-dev-Customer_Wallets` | `COMP#{companyId}` | `WALLET` | | |
| 11| `oh-dev-Chat_Messages` | `CONV#{companyId}#{shopId}` | `MSG#{timestamp}` | GSI1: `is_read#created_at` | |
| 12| `oh-dev-B2B_Orders` | `ORDER#{orderId}` | `META` | GSI1: `COMP#{companyId}` + `created_at` | |
| 13| `oh-dev-B2B_Order_Items` | `ORDER#{orderId}` | `ITEM#{shopId}#{skuCode}` | | |
| 14| `oh-dev-B2B_Shipments_Invoices`| `ORDER#{orderId}` | `SHIP#{shopId}#{shipId}` | GSI1: `shop_id` + `created_at` | |
| 15| `oh-dev-Shop_Settlements` | `SHOP#{shopId}` | `SETTLE#{orderId}` | GSI1: `status` | |
| 16| `oh-dev-Inventory_Stock` | `SKU#{shopId}#{skuCode}` | `WAREHOUSE#{whId}` | | |
| 17| `oh-dev-Inventory_Reservations`| `ORDER#{orderId}` | `HOLD#{shopId}#{skuCode}` | GSI1: `status#expires_at` | `expires_at` |
| 18| `oh-dev-Payment_Transactions` | `ORDER#{orderId}` | `TXN#{txnId}` | GSI1: `company_id#status` | |
| 19| `oh-dev-Saga_Execution_Logs` | `SAGA#{sagaId}` | `STEP#{seq}#{stepName}` | GSI1: `ORDER#{orderId}` | |
| 20| `oh-dev-Idempotency_Records` | `id` | `sort_key` | | `expiration` |
| 21| `oh-dev-Shop_Notifications` | `SHOP#{shopId}` | `NOTIF#{timestamp}` | GSI1: `is_read#created_at` | |
| 22| `oh-dev-Support_Tickets` | `TICKET#{ticketId}` | `META` | GSI1: `shop_id#status` | |
| 23| `oh-dev-Customer_Behavior_Events`| `COMP#{companyId}`| `EVT#{timestamp}#{skuCode}`| GSI1: `event_type#created_at` | `ttl_retention` |

---

## 4. Chế Độ Vận Hành 1: Local Runner (Phát triển & Demo Offline Tức Thì)

Để 2 người lập trình viên làm việc ngay trên máy tính mà không cần tốn tiền tài khoản AWS, hệ thống cung cấp **Local Runner**:

```bash
# 1. Cài đặt các thư viện Python
pip install boto3 aws-lambda-powertools pydantic fastapi uvicorn

# 2. Khởi chạy Backend Local Runner (Cổng 8000)
python server/local_runner.py

# 3. Khởi chạy Frontend React Vite (Cổng 3000)
cd web
npm install
npm run dev
```

- Trình duyệt tự động mở `http://localhost:3000`.
- Hỗ trợ thanh chuyển vai trò (Khách / 3 Shop / Admin).
- Giả lập đầy đủ: Lưu trữ in-memory/sqlite cho 23 bảng, Step Functions Saga chạy cục bộ, sinh mã VietQR thật, chuông reo đơn mới và bảng tiêm lỗi demo.

---

## 5. Chế Độ Vận Hành 2: Triển Khai Lên AWS Cloud Thật Bằng AWS SAM

Khi hoàn tất code và chuẩn bị báo cáo chính thức trước hội đồng, chỉ cần thực hiện quy trình sau:

### Bước 1: Cấu hình tài khoản AWS CLI
```bash
aws configure
# Nhập AWS Access Key ID, Secret Access Key, Region: ap-southeast-1
aws sts get-caller-identity
```

### Bước 2: Build & Deploy với AWS SAM
```bash
sam build
sam deploy --guided --stack-name officehub-prod --region ap-southeast-1
```
SAM CLI sẽ tự động:
1. Tạo 23 bảng DynamoDB kèm GSI và kích hoạt TTL.
2. Đóng gói và upload toàn bộ Lambda functions bằng Python 3.12.
3. Tạo máy trạng thái Step Functions Standard `CheckoutSaga`.
4. Tạo API Gateway HTTP API kèm JWT Authorizer.
5. Tạo hàng đợi SQS DLQ và SNS Topic cảnh báo email.
6. Thiết lập Amazon EventBridge Custom Event Bus.

### Bước 3: Nạp dữ liệu mẫu lên Cloud
```bash
python seed/seed.py --prefix oh-dev- --region ap-southeast-1
```

### Bước 4: Deploy Frontend lên S3 & CloudFront
```bash
cd web
npm run build
aws s3 sync dist/ s3://officehub-web-bucket/ --delete
aws cloudfront create-invalidation --distribution-id <DISTRIBUTION_ID> --paths "/*"
```

---

## 6. Chiến Lược Tối Ưu Chi Phí Đám Mây (FinOps — Dưới $0/tháng)

1. **DynamoDB On-Demand**: Chỉ trả phí khi có request phát sinh, nằm trọn trong hạn mức miễn phí 25 GB.
2. **Lambda**: Dưới 1 triệu request/tháng $\rightarrow$ Luôn miễn phí vĩnh viễn (Always Free).
3. **Step Functions Standard**: Dưới 4.000 transition/tháng $\rightarrow$ Miễn phí (đủ cho 600 đơn hàng demo).
4. **CloudFront & S3**: Hạn mức Free Tier 1 TB truyền dữ liệu mỗi tháng.
5. **Dọn dẹp sau khi bảo vệ**:
   ```bash
   sam delete --stack-name officehub-prod
   ```
