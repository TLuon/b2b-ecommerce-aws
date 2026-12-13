# Kế Hoạch Triển Khai Chi Tiết — Thành Viên B (`planB`)

**Vai trò:** *Advanced E-Commerce & Big Data/AI Cloud Lead* (50% khối lượng đồ án **OfficeHub B2B Enterprise**)  
**Tài liệu đối chiếu:**
- [10-task-assignment-person-b.md](../plan/10-task-assignment-person-b.md)
- [09-task-assignment-person-a.md](../plan/09-task-assignment-person-a.md)
- [02-erd.md](../plan/02-erd.md) | [03-spec.md](../plan/03-spec.md) | [04-api-spec.md](../plan/04-api-spec.md)
- [06-setup.md](../plan/06-setup.md) | [07-seed-data.md](../plan/07-seed-data.md) | [08-test-plan.md](../plan/08-test-plan.md)

---

## 1. Chiến Lược Tổng Thể & Nguyên Tắc Tối Ưu Hóa

Kế hoạch chia thành **7 giai đoạn (GĐ 0 → GĐ 6)** sắp xếp theo **thứ tự phụ thuộc (Critical Path)**: *những module mà Thành viên A cần để ghép vào Checkout/Saga sẽ được hoàn thành sớm nhất*.

### 4 Nguyên tắc tối ưu xuyên suốt dự án
1. **Kiến trúc Dual-Mode (Viết 1 lần, chạy cả Local lẫn AWS):**
   - Tầng `backend/database/client.py` và `backend/database/redis_client.py` áp dụng **Repository Pattern**: khi `APP_ENV=local` tự động chạy SQLite/In-Memory; khi `APP_ENV=aws` chuyển sang `boto3` DynamoDB + Redis + EventBridge + Athena thật. **Không phải viết lại nghiệp vụ 2 lần.**
2. **Contract-First (Chốt hợp đồng A ↔ B trước khi code tính năng):**
   - Ngay từ **Giai đoạn 0**, chốt file `backend/common/contracts.py` định nghĩa chuẩn 4 điểm giao tiếp A ↔ B. Nhờ đó 2 thành viên code song song 100% độc lập (dùng mock stub khi bên kia chưa hoàn thiện), lúc ghép chỉ đổi cấu hình wiring.
3. **Zero-Conflict Git Workflow:**
   - Thành viên B phát triển trên nhánh `feat/person-b-*` (Thành viên A trên `feat/person-a-*`), mỗi domain nằm ở **1 file riêng** (`vouchers.py`, `wallet.py`, `tenders.py`...), hạn chế tối đa sửa chung file.
4. **FinOps Free Tier (0 USD/tháng) & Demo-Proof:**
   - Các dịch vụ AWS tính phí theo giờ (ElastiCache Redis, Kinesis Firehose) được bọc bằng cờ cấu hình trong `aws/template.yaml` (bật khi bảo vệ hoặc chạy fallback Serverless miễn phí).
   - AI Semantic Search & Copilot dùng **hybrid engine** (thuật toán tìm kiếm ngữ nghĩa + tối ưu combo theo ngân sách chạy nội bộ làm lõi, tùy chọn kết nối LLM nếu có API key) để **không bao giờ lỗi mạng hay hết quota** khi bảo vệ trước Hội đồng.

### Sơ đồ Lộ trình & Điểm đồng bộ song song Người A ↔ Người B

```mermaid
flowchart LR
    subgraph Sync0["Điểm đồng bộ 0 (Chốt nền)"]
        G0["GĐ 0: Contracts A↔B<br/>DB Adapter + Seed B"]
    end

    subgraph TrackB["Lộ trình Thành viên B"]
        G1["GĐ 1: Voucher, Ví sàn,<br/>Flash Sale + Redis"]
        G2["GĐ 2: Đấu thầu B2B,<br/>Chat, Review & Khiếu nại"]
        G3["GĐ 3: AI Copilot, CDP,<br/>Athena SQL & Admin Ops"]
        G4["GĐ 4: AWS Cloud IaC<br/>EventBridge, WAF, Data Lake"]
        G5["GĐ 5: Frontend React<br/>8 Màn hình của B"]
        G6["GĐ 6: Tích hợp A+B,<br/>k6 100 VUs & Bảo vệ"]
    end

    subgraph SyncPoints["Điểm bàn giao cho Người A"]
        S1(["Bàn giao 1:<br/>apply_vouchers, wallet T3/C3,<br/>Redis cache cho GET /products"])
        S2(["Bàn giao 2:<br/>EventBridge listener T5,<br/>Chaos flag FAULT_INJECT"])
        S3(["Bàn giao 3:<br/>Saga Inspector UI,<br/>Tender→Checkout & E2E Demo"])
    end

    G0 --> G1 --> G2 --> G3 --> G4 --> G5 --> G6
    G1 -.-> S1
    G3 -.-> S2
    G4 -.-> S2
    G5 -.-> S3
    G6 -.-> S3
```

---

## 2. Kế Hoạch Chi Tiết Từng Giai Đoạn

---

### GIAI ĐOẠN 0 — Dựng Nền Tảng Chung, Database Adapter & Hợp Đồng Tích Hợp A ↔ B
> **Mục tiêu:** Tạo bộ khung chạy được ngay trên máy cá nhân, thống nhất 4 hợp đồng A ↔ B để 2 thành viên làm song song không xung đột.

- **Đang làm gì:** Chuẩn hóa cấu hình Python/React, chốt schema 11 bảng DynamoDB của B, xây tầng kết nối DB/Redis Dual-Mode, chốt `contracts.py` và dựng `local_runner.py`.
- **Những gì cần làm:**
  1. Tạo nhánh làm việc riêng: `git checkout -b feat/person-b`.
  2. Cấu hình nền Backend:
     - `backend/requirements.txt` (`boto3`, `aws-lambda-powertools`, `pydantic`, `fastapi`, `uvicorn`, `redis`, `pytest`, `httpx`).
     - `backend/common/config.py` (`APP_ENV`, `TABLE_PREFIX=oh-dev-`, `DEMO_MODE`, `FAULT_INJECT`, `REDIS_URL`).
     - `backend/common/errors.py` (chuẩn hóa lỗi HTTP: `403`, `409`, `422 FLASH_SALE_SOLD_OUT`, `422 VOUCHER_INVALID`, `409 WALLET_CONFLICT`...).
     - `backend/common/authz.py` (đọc JWT Cognito hoặc header `X-Demo-User` khi `DEMO_MODE=true` cho Role Switcher).
  3. **Chốt hợp đồng A ↔ B (`backend/common/contracts.py`):**
     - `apply_vouchers(cart_items, platform_code, shop_codes)`
     - `debit_wallet(company_id, order_id, amount)` & `refund_wallet(company_id, order_id, amount, reason)`
     - `publish_event(detail_type, payload)` (chuẩn hóa sự kiện `officehub.order.confirmed`)
     - `create_order_from_tender(tender_id, company_id, shop_id, bid_data)` (kèm mock stub để B test độc lập trước khi A xong `POST /orders/checkout`).
  4. **Tầng Database (`backend/database/`):**
     - `tables.py`: Khai báo schema 11 bảng của B (PK, SK, GSI, TTL).
     - `client.py`: Adapter Dual-Mode (SQLite cục bộ mô phỏng đúng `get_item`, `put_item`, `query`, `update_item` có `ConditionExpression` Optimistic Lock `version` & lọc TTL `expires_at > now`, và chuyển sang `boto3` khi `APP_ENV=aws`).
     - `redis_client.py`: Wrapper `redis-py` có fallback In-Memory + `threading.Lock()` cho `DECR` nguyên tử khi chạy Local.
     - `seed.py`: Nạp đầy đủ dữ liệu mẫu của B theo [07-seed-data.md](../plan/07-seed-data.md) (`OFFICEHUB10`, `FREESHIP50`, `ANPHAT50K`, `MINHLONG100K`, `HOANGGIA5P`, ví `COMP-001/002/003`, gói thầu `TND-2026-001`, chat mẫu, reviews, ticket `TCK-2026-0001`, Flash Sale mẫu) + dữ liệu tham chiếu tối thiểu (3 shop, 10 SKU, 3 công ty).
  5. `backend/local_runner.py`: FastAPI entrypoint tự động gắn router từ `backend/api/` và bật CORS cho `localhost:3000`.
- **Cách làm tối ưu:**
  - Mô phỏng `ConditionExpression` (kiểm tra `version == expected`) ngay trong `client.py` bản Local để test Optimistic Locking của Ví và Flash Sale chính xác y hệt DynamoDB thật.
- **Đồng bộ hóa:**
  - **Với Người B:** Bao phủ toàn bộ 11 bảng DynamoDB mục 3.1 và Local Runner trong [06-setup.md](../plan/06-setup.md).
  - **Với Người A:** `contracts.py` chốt cứng định dạng `orderId`, `companyId`, `shopId`, `totalAmount`, mã lỗi và chữ ký hàm dùng chung.

---

### GIAI ĐOẠN 1 — Voucher Đa Tầng, Ví Điện Tử Sàn & Flash Sale Redis *(Ưu tiên cao — mở khóa cho Người A)*
> **Mục tiêu:** Hoàn thành sớm 3 module nghiệp vụ mà luồng Checkout/Saga của Người A gọi trực tiếp sang.

- **Đang làm gì:** Xây dựng trọn vẹn hệ thống khuyến mãi đa tầng (Sàn + Shop), Ví sàn có Optimistic Locking + Loyalty Points, và Flash Sale chịu tải cao bằng Redis.
- **Những gì cần làm:**
  1. **`backend/api/vouchers.py`** (FR-30):
     - `GET /vouchers`: Trả về voucher sàn (`Platform_Vouchers`) và voucher shop (`Shop_Vouchers`) còn hiệu lực.
     - `POST /shops/{shopId}/vouchers`: Cho `SHOP_OWNER` tạo mã giảm giá riêng.
     - Hàm lõi `apply_vouchers(cart, voucher_codes)`: Tính tuần tự giảm giá Shop → giảm giá Sàn, kiểm tra `min_order_value`, áp trần `max_discount_cap`, kiểm tra `used_count < usage_limit`, trả về bảng kê chi tiết và `final_payable_amount`.
  2. **`backend/api/wallet.py`** (FR-40 → FR-43):
     - `GET /wallet/balance`: Xem số dư, `reward_points`, hạng thành viên (`STANDARD`, `SILVER`, `GOLD` giảm thêm 1.5%, `PLATINUM`) và lịch sử `Wallet_Transactions`.
     - `POST /wallet/pay`: Trừ tiền ví bằng Optimistic Locking (`version = :v AND balance >= :amt`).
     - Các hàm dịch vụ nội bộ: `debit_wallet` (Saga T3 của A), `refund_wallet` (Saga C3 của A & Admin hoàn tiền khiếu nại), `credit_loyalty_points` (EventBridge listener).
  3. **`backend/api/flash_sales.py`** (FR-31, FR-32):
     - `GET /flash-sales/active`: Trả về danh sách SKU Flash Sale kèm `remaining_qty`, `flash_price`, `ends_at`.
     - `POST /flash-sales/{campaignId}/claim`: Đọc & trừ nguyên tử quota ngay trên `redis_client` (< 2ms). Hết quota trả ngay `422 FLASH_SALE_SOLD_OUT` tại RAM, không chạm DynamoDB.
     - Helper cache `get_or_set_products_cache()` trong `redis_client.py` cho `GET /products` của A (kèm hàm invalidate).
  4. **Unit Tests (`tests/unit/`):** `test_vouchers.py` (`TC-12`), `test_wallet.py` (`TC-14`), `test_flash_sales.py`.
- **Cách làm tối ưu:**
  - Dùng số nguyên `int` (VNĐ) tuyệt đối để không sai số tiền tệ.
  - Mọi giao dịch cộng/trừ ví gắn `idempotency_key` lưu trong `Idempotency_Records` để chống hoàn/trừ tiền lặp 2 lần.
- **Đồng bộ hóa:**
  - **Với Người B:** Hoàn thành mục 3.3 (endpoints 1–5), bảng 1, 2, 3, 8, 9, 10 và `TC-12`, `TC-14`.
  - **Với Người A:** Bàn giao hàm thật `apply_vouchers`, `debit_wallet`/`refund_wallet` và Redis cache để A gắn vào `POST /carts/price`, `GET /products`, Saga T0, T3, C3.

---

### GIAI ĐOẠN 2 — Đấu Thầu Ngược B2B, In-App Chat & Hậu Mãi Trọng Tài
> **Mục tiêu:** Hoàn thiện trọn bộ tính năng sàn TMĐT B2B nâng cao (E-Procurement, Realtime Chat, Post-Sale Maker-Checker).

- **Đang làm gì:** Xây dựng sàn đấu thầu ngược B2B, hộp thoại Chat Khách–Shop và hệ thống Đánh giá 5 sao + Khiếu nại hoàn tiền ví.
- **Những gì cần làm:**
  1. **`backend/api/tenders.py`** (FR-50 → FR-52):
     - `POST /tenders`: Doanh nghiệp đã `VERIFIED` KYB mở gói thầu (chặn `PENDING_KYB` trả `403 COMPANY_NOT_VERIFIED`).
     - `GET /tenders` & `GET /tenders/{id}`: Danh sách gói thầu + bảng so sánh hồ sơ chào giá (`Tender_Bids`).
     - `POST /tenders/{id}/bid`: `SHOP_OWNER` nộp hồ sơ chào giá (`bidUnitPrice`, `totalBidAmount <= maxBudget`, `warrantyMonths`, `deliveryDays`).
     - `POST /tenders/{id}/award`: Chốt trao thầu → trạng thái `AWARDED` và gọi `contracts.create_order_from_tender(...)` sinh đơn hàng khóa giá thầu.
  2. **`backend/api/chat.py`** (FR-55, FR-56):
     - `GET /chat/conversations`: Danh sách cuộc hội thoại kèm `unreadCount`.
     - `GET /chat/conversations/{convId}/messages` & `POST /chat/messages`: Gửi tin nhắn, link SKU hoặc ảnh đính kèm, cập nhật `is_read`.
  3. **`backend/api/reviews_tickets.py`** (FR-65 → FR-67):
     - `POST /orders/{id}/reviews`: Chấm 1–5 sao và nhận xét sản phẩm.
     - `POST /orders/{id}/support-tickets`: Gửi ticket khiếu nại kèm ảnh bằng chứng & số tiền bồi thường.
     - `GET /support-tickets`: Lấy danh sách ticket theo phân quyền (Khách / Shop / Admin).
     - `PATCH /shops/{shopId}/support-tickets/{id}/respond`: Shop gửi giải trình.
     - `PATCH /admin/support-tickets/{id}/resolve`: **Trọng tài Maker-Checker** — Admin duyệt bồi thường → gọi `wallet.refund_wallet()` cộng tiền vào ví khách + ghi điều chỉnh trừ vào `Shop_Settlements`.
  4. **Unit Tests (`tests/unit/`):** `test_tenders.py` (`TC-13`), `test_chat.py` (`TC-15`), `test_reviews_tickets.py` (`TC-14`).
- **Cách làm tối ưu:**
  - Dùng khóa `PK = CONV#{companyId}#{shopId}`, `SK = MSG#{iso_timestamp}` để truy vấn lịch sử chat tuần tự không cần scan.
  - Gắn idempotency key `TICKET_REFUND#{ticketId}` cho bước Admin duyệt bồi thường.
- **Đồng bộ hóa:**
  - **Với Người B:** Hoàn thành mục 3.3 (endpoints 6–14), bảng `B2B_Tenders`, `Tender_Bids`, `Chat_Messages`, `Support_Tickets`, `TC-13`, `TC-14`, `TC-15`.
  - **Với Người A:** Luồng `award` → `POST /orders/checkout` và `resolve ticket` → điều chỉnh `Shop_Settlements` kết nối qua `contracts.py`.

---

### GIAI ĐOẠN 3 — AI Semantic Search, Procurement Copilot, CDP & Quản Trị Sàn
> **Mục tiêu:** Hoàn thiện nhóm tính năng nổi bật nhất khi bảo vệ (AI Copilot, Athena SQL Data Lake, Platform Admin & Công tắc Tiêm lỗi Chaos Engineering).

- **Đang làm gì:** Xây dựng AI tìm kiếm & lên combo tối ưu ngân sách từ 3 shop, tracking hành vi CDP, truy vấn SQL Data Lake và API Quản trị Sàn.
- **Những gì cần làm:**
  1. **`backend/api/ai_copilot.py`** (FR-70 → FR-73):
     - `POST /ai/search`: Tìm kiếm ngữ nghĩa tiếng Việt (chuẩn hóa dấu, từ đồng nghĩa, khớp ngữ cảnh ngành hàng).
     - `POST /ai/procurement-copilot`: Nhận prompt ngân sách (vd: *"Ngân sách 20 triệu cho 15 nhân viên mới"*) → trích xuất ngân sách & nhu cầu → tối ưu combo từ 3 shop thỏa `qty >= moq`, đúng `order_increment`, áp chiết khấu bậc thang, tổng `<= budget` → trả về payload sẵn sàng 1-click thêm vào giỏ.
     - `GET /recommendations/frequently-bought-together`: 3 combo liên shop (`COMBO-PRINT-SETUP`, `COMBO-NEW-STAFF`, `COMBO-WAREHOUSE`).
     - `GET /recommendations/for-you`: Gợi ý cá nhân hóa dựa trên `Customer_Behavior_Events`.
  2. **`backend/api/analytics.py`** (FR-83):
     - `POST /analytics/events`: Thu thập `VIEW`, `SEARCH`, `ADD_CART`, `ABANDON` với `ttl_retention = now + 90 ngày`.
     - `POST /admin/analytics/athena-query`: Chạy Amazon Athena thật khi `APP_ENV=aws`, và chạy SQL an toàn (`SELECT`-only) trên view `parquet_orders` trong SQLite khi `APP_ENV=local`, trả về chuẩn `queryExecutionId`, `executionTimeMs`, `dataScannedMb`, `results`.
  3. **`backend/api/admin.py`** (FR-03, FR-10, FR-64, FR-84):
     - `PATCH /admin/companies/{id}/credit`: Duyệt KYB `PENDING_KYB` → `VERIFIED` và cấp hạn mức Net-30.
     - `PATCH /admin/shops/{shopId}`: Duyệt `ACTIVE` / đình chỉ `SUSPENDED` và cấu hình hoa hồng 5–6%.
     - `POST /admin/settlements/{id}/payout`: Duyệt giải ngân đối soát cho shop.
     - `GET /admin/demo/fault-injection` & `POST /admin/demo/fault-injection`: Bật/tắt cờ `FAULT_INJECT` (`NONE`, `HOLD_FAIL`, `PAYMENT_FAIL`, `SHIPPING_FAIL`).
  4. **Unit Tests (`tests/unit/`):** `test_ai_copilot.py` (`TC-16`), `test_analytics.py` (`TC-18`), `test_admin.py`.
- **Cách làm tối ưu:**
  - Cung cấp sẵn 4 câu SQL mẫu bấm-chọn-nhanh trên Athena Console để tránh gõ sai khi demo.
- **Đồng bộ hóa:**
  - **Với Người B:** Hoàn thành toàn bộ 18+ API của B (endpoints 15–18 + Admin), `TC-16`, `TC-18`.
  - **Với Người A:** Cờ `FAULT_INJECT` từ Admin Panel điều khiển trực tiếp kịch bản tiêm lỗi T2/T3/T4 trong Step Functions Saga của A.

---

### GIAI ĐOẠN 4 — Hạ Tầng AWS Cloud Nâng Cao & Infrastructure as Code (`aws/`)
> **Mục tiêu:** Định nghĩa toàn bộ hạ tầng đám mây nâng cao của B bằng AWS SAM IaC, triển khai được lên `ap-southeast-1` trong giới hạn Free Tier.

- **Đang làm gì:** Cấu hình EventBridge, AWS WAF, S3 Data Lake + Athena, CloudWatch Dashboard, KMS/Secrets Manager, PITR và script deploy.
- **Những gì cần làm:**
  1. **`aws/eventbridge/`**: Custom Event Bus `officehub-events` + Rule nghe `officehub.order.confirmed` từ Lambda T5 của A → kích hoạt `backend/api/event_handlers.py` (cộng điểm ví, ghi CDP, bắn email SNS).
  2. **`aws/waf/web-acl.json`**: AWS WAFv2 với Managed Rules (`CommonRuleSet`, `SQLiRuleSet`) + Rate-Based Rule (`100 req/phút/IP`).
  3. **`aws/athena/`**: `create_tables.sql` (External Table `parquet_orders` trên S3 Data Lake) và `sample_queries.sql`.
  4. **`aws/cloudwatch/dashboard.json`**: Dashboard `OfficeHub-Operations` (API Latency/Errors, Step Functions Succeeded/Failed, DynamoDB Throttles, SQS DLQ, WAF Blocked).
  5. **`aws/template.yaml` & `aws/scripts/`**: Khai báo 11 bảng của B (On-Demand, `PointInTimeRecoveryEnabled: true`, KMS SSE, TTL, DynamoDB Streams), S3 Data Lake, Athena WorkGroup, EventBridge, SNS, Secrets Manager, tham số `EnablePaidAddons=false` + script `deploy.ps1` / `destroy.ps1`.
- **Cách làm tối ưu:**
  - Dùng tiền tố `!Sub "oh-${Stage}-..."` để A và B có thể test deploy độc lập (`dev-a`, `dev-b`) trước khi gộp vào `officehub-prod`.
- **Đồng bộ hóa:**
  - **Với Người B:** Đủ 5 trụ cột Cloud nâng cao mục 3.2 (EventBridge, Redis, S3+Athena, WAF+KMS, CloudWatch+PITR).
  - **Với Người A:** Dùng chung `aws/template.yaml` (chia 2 khu vực comment rõ ràng A/B), EventBridge nhận đúng payload T5 của A, CloudWatch giám sát cả Step Functions & DLQ của A.

---

### GIAI ĐOẠN 5 — Frontend React 18 + Vite — 8 Màn Hình Thành Viên B (`frontend/`)
> **Mục tiêu:** Hoàn thiện 8 màn hình giao diện mượt mà, trực quan, chia tách code sạch với 7 màn hình của Người A.

- **Đang làm gì:** Dựng layout dùng chung (nếu chưa có), tách `ecosystemApi.ts` / `walletStore.ts` và xây dựng 8 màn hình của B.
- **Những gì cần làm:**
  1. **Nền tảng Frontend (`frontend/`):** Vite + React 18 + TypeScript + Tailwind CSS + `lucide-react` + `zustand` + `react-router-dom`; `components/layout/` (`Header`, `RoleSwitcher` chuyển nhanh Khách / 3 Shop / Admin); `services/ecosystemApi.ts`; `stores/walletStore.ts`.
  2. **8 Màn hình của Thành viên B:**
     - **Màn hình 1 (`pages/buyer/FlashSaleHomePage.tsx`):** Flash Sale đếm ngược realtime, thanh tiến trình quota, khối *"Thường mua cùng nhau"* + khung **AI Procurement Copilot** (`components/ecosystem/CopilotWidget.tsx`) 1-click thêm combo vào giỏ hàng.
     - **Màn hình 2 (`components/ecosystem/ChatDrawer.tsx`):** Khung Chat trực tiếp Khách – Shop kèm đính kèm sản phẩm & thông báo chưa đọc.
     - **Màn hình 3 (`pages/buyer/WalletPage.tsx`):** Số dư Ví OfficeHub, hạng thành viên (`GOLD`/`SILVER`), điểm thưởng, lịch sử hoàn tiền tức thì.
     - **Màn hình 4 (`pages/buyer/TendersPage.tsx`):** Mở gói thầu B2B, bảng so sánh giá & bảo hành của các shop, nút Trao thầu (Award).
     - **Màn hình 5 (`pages/buyer/PostSalePage.tsx`):** Xem ảnh giao hàng POD, đánh giá 1–5 sao, form gửi Ticket khiếu nại kèm ảnh hàng lỗi.
     - **Màn hình 6 (`pages/seller/SellerVouchersTendersPage.tsx`):** Cổng cửa hàng — Tạo Voucher shop & xem/nộp giá chào thầu B2B.
     - **Màn hình 7 (`pages/admin/AdminOperationsPage.tsx`):** Quản trị sàn — Duyệt Shop, duyệt KYB, bảng đối soát hoa hồng 5% + giải ngân, **Trọng tài Khiếu nại** (duyệt bồi thường cộng tiền vào ví).
     - **Màn hình 8 (`pages/admin/AdminCloudOpsPage.tsx`):** Quản trị sàn Cloud Ops — **Saga Inspector** (trực quan hóa chuỗi T0 → T5 & C3 → C1 từ API trace của A), **Bảng Công Tắc Tiêm Lỗi (Chaos Engineering)** và **Athena SQL Console** kèm biểu đồ doanh thu 3 shop.
- **Cách làm tối ưu:**
  - Dùng chung bộ component UI chuẩn hóa (`StatusBadge`, format VNĐ, `RoleSwitcher`) để 7 màn hình của A và 8 màn hình của B ghép lại thành một trải nghiệm liền mạch.
- **Đồng bộ hóa:**
  - **Với Người B:** Đủ 8/8 màn hình mục 3.4 trong [10-task-assignment-person-b.md](../plan/10-task-assignment-person-b.md).
  - **Với Người A:** `CopilotWidget` nạp thẳng SKU vào `cartStore` của A; `AdminCloudOpsPage` hiển thị đồ thị Saga của A và bật/tắt công tắc tiêm lỗi cho demo của cả nhóm.

---

### GIAI ĐOẠN 6 — Tích Hợp Toàn Trình A + B, Load Test k6 & Tổng Duyệt Bảo Vệ (`tests/`)
> **Mục tiêu:** Chứng minh hệ thống ghép A + B chạy trơn tru 100%, vượt qua bài test tải đột biến Flash Sale và sẵn sàng bảo vệ đồ án.

- **Đang làm gì:** Kiểm thử tích hợp liên thông A ↔ B, chạy k6 100 VUs, deploy AWS Cloud thật, chụp đủ bộ minh chứng và diễn tập thuyết trình.
- **Những gì cần làm:**
  1. **Kiểm thử E2E A + B:**
     - Luồng chuẩn: AI Copilot (B) → Giỏ 3 shop + Voucher đa tầng (A+B) → Thanh toán Ví/VietQR + Saga (A+B) → EventBridge cộng điểm ví & ghi CDP (B) → Giao hàng & Đối soát 5% (A) → Khiếu nại hoàn tiền ví (B) → Athena SQL (B).
     - Luồng tiêm lỗi: Bật `FAULT_INJECT=PAYMENT_FAIL` / `SHIPPING_FAIL` trên Admin UI (B) → A đặt hàng → Saga tự động rollback C3 → C2 → C1, tiền ví trả về nguyên vẹn, Saga Inspector (B) hiển thị nhánh bù trừ màu đỏ/cam.
  2. **Load test Flash Sale (`tests/load/test_flash_sale.js`):**
     - **k6 bắn 100 VUs đồng thời** tranh mua 10 suất Flash Sale (`TC-17`) → xác nhận p95 latency Redis < 2ms, đúng 10 thành công, 90 từ chối `422 FLASH_SALE_SOLD_OUT`, **0 âm kho**.
  3. **Deploy Cloud & Chụp minh chứng nghiệm thu** (theo mục 3 [08-test-plan.md](../plan/08-test-plan.md)):
     - Deploy stack `officehub-prod` trên `ap-southeast-1`, nạp `seed.py`.
     - Chụp minh chứng: Kết quả Athena SQL, Ví hoàn tiền khiếu nại, Đối soát 5%, AWS WAF & CloudWatch Dashboard, Saga Inspector xanh & đỏ.
  4. **Tổng duyệt 5 bước Demo của Thành viên B:** AI Copilot → Voucher đa tầng → Đấu thầu ngược B2B → Khiếu nại hoàn tiền ví → Athena SQL & Công tắc tiêm lỗi.

---

## 3. Ma Trận Kiểm Chứng Đồng Bộ Hóa (Traceability Matrix)

### A. Đồng bộ 100% nhiệm vụ Thành viên B

| Hạng mục được giao | Yêu cầu chi tiết | Giai đoạn | File chính | Test Case |
|---|---|---|---|---|
| 11 bảng DynamoDB | Vouchers, Wallet, Flash Sale, Tenders, Chat, Tickets, CDP, Idempotency | GĐ 0, GĐ 4 | `backend/database/tables.py`, `aws/template.yaml` | Unit test CRUD + TTL |
| Voucher đa tầng (Sàn + Shop) | `GET /vouchers`, `POST /shops/{id}/vouchers`, `apply_vouchers` | GĐ 1, GĐ 5 | `backend/api/vouchers.py` | `TC-12` |
| Flash Sale + Redis (< 2ms) | `GET /flash-sales/active`, Redis quota, k6 100 VUs | GĐ 1, GĐ 5, GĐ 6 | `backend/api/flash_sales.py`, `tests/load/test_flash_sale.js` | `TC-17` |
| Ví sàn & Hoàn tiền tức thì | `GET /wallet/balance`, `POST /wallet/pay`, Optimistic Lock | GĐ 1, GĐ 5 | `backend/api/wallet.py` | `TC-14` |
| Đấu thầu ngược B2B | `POST/GET /tenders`, `/bid`, `/award` | GĐ 2, GĐ 5 | `backend/api/tenders.py` | `TC-13` |
| In-App Chat Khách – Shop | `GET /chat/conversations`, `POST /chat/messages` | GĐ 2, GĐ 5 | `backend/api/chat.py` | `TC-15` |
| Đánh giá 5 sao & Khiếu nại trọng tài | `/reviews`, `/support-tickets`, `/admin/.../resolve` | GĐ 2, GĐ 5 | `backend/api/reviews_tickets.py` | `TC-14` |
| AI Search & Procurement Copilot | `/ai/search`, `/ai/procurement-copilot`, cross-shop combo | GĐ 3, GĐ 5 | `backend/api/ai_copilot.py` | `TC-16` |
| EventBridge Event-Driven | Custom Bus `officehub-events`, listener `order.confirmed` | GĐ 4 | `aws/eventbridge/`, `backend/api/event_handlers.py` | E2E tích hợp T5 |
| S3 Data Lake + Athena SQL | CDC Streams → S3 Parquet → `POST /admin/analytics/athena-query` | GĐ 3, GĐ 4, GĐ 5 | `backend/api/analytics.py`, `aws/athena/` | `TC-18` |
| AWS WAF, KMS, CloudWatch, PITR | Rate limit 100 req/phút, mã hóa, Dashboard, Chaos Panel | GĐ 3, GĐ 4, GĐ 5 | `aws/waf/`, `aws/cloudwatch/`, `backend/api/admin.py` | Demo Tiêm lỗi & WAF |
| 8 Màn hình Frontend | Buyer (5), Seller (1), Admin (2 gồm Saga Inspector) | GĐ 5 | `frontend/src/pages/` & `components/ecosystem/` | Demo 5 bước của B |

### B. Đồng bộ 4 Hợp Đồng Tích Hợp Người A ↔ Người B

| # | Hợp đồng | Chiều tương tác | Trách nhiệm của B | Trách nhiệm của A | Cách kiểm chứng đồng bộ |
|---|---|---|---|---|---|
| **C1** | **Voucher Pricing** | A gọi B | Cung cấp `apply_vouchers(cart, codes)` (GĐ 1) | Gọi ở `POST /carts/price` và Saga `T0` | Đơn 3 shop áp `OFFICEHUB10` + `ANPHAT50K` ra đúng tổng tiền |
| **C2** | **Wallet Pay & Refund** | A gọi B | Cung cấp `debit_wallet` (T3) & `refund_wallet` (C3) (GĐ 1) | Gọi ở `t3_process_payment` & `c3_refund_or_unlock` | Bật `SHIPPING_FAIL` khi trả Ví → tiền hoàn về ví 100% |
| **C3** | **EventBridge `order.confirmed`** | A phát → B nghe | Dựng `officehub-events` + Rule cộng điểm ví, ghi CDP, SNS (GĐ 4) | Phát event đúng schema tại `t5_confirm_notify` | Đơn hoàn tất T5 → điểm thưởng ví tự tăng & CDP ghi nhận |
| **C4** | **Redis Cache, Tender & Chaos** | Hai chiều | Cung cấp Redis cache cho `GET /products`, gọi `POST /orders/checkout` khi chốt thầu, cung cấp `FAULT_INJECT` & UI Saga Inspector | Đọc cache Redis ở `GET /products`, cung cấp `POST /orders/checkout` & `GET /sagas/{id}/trace`, đọc `FAULT_INJECT` ở T2/T3/T4 | Trao thầu tạo đơn thật; bật Chaos trên Admin UI làm Saga A rollback ngay lập tức |

---

## 4. Checklist Theo Dõi Tiến Độ Thực Hiện

- [x] **Giai đoạn 0:** Nhánh `feat/person-b`, cấu hình nền, `contracts.py`, DB Dual-Mode + Redis wrapper + `seed.py` + `local_runner.py` *(chi tiết: [B0.md](B0.md))*
- [x] **Giai đoạn 1:** `vouchers.py` + `wallet.py` + `flash_sales.py` + Unit tests (bàn giao C1 & C2 cho Người A) *(chi tiết: [B1.md](B1.md))*
- [x] **Giai đoạn 2:** `tenders.py` + `chat.py` + `reviews_tickets.py` + Unit tests *(chi tiết: [B2.md](B2.md))*
- [x] **Giai đoạn 3:** `ai_copilot.py` + `analytics.py` + `admin.py` (Chaos Engineering) + Unit tests *(chi tiết: [B3.md](B3.md))*
- [x] **Giai đoạn 4:** `aws/eventbridge/`, `aws/waf/`, `aws/athena/`, `aws/cloudwatch/`, `aws/template.yaml` (phần B) & `aws/scripts/` *(chi tiết: [B4.md](B4.md))*
- [x] **Giai đoạn 5:** Frontend 8 màn hình React 18 + Vite (Buyer 5, Seller 1, Admin 2) *(chi tiết: [B5.md](B5.md))*
- [x] **Giai đoạn 6:** Ghép nhánh A + B, chạy k6 100 VUs Flash Sale, kiểm thử TC-12 → TC-18, deploy AWS Cloud & tổng duyệt bảo vệ
