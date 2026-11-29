# 02 — Thiết kế dữ liệu toàn diện (ERD)

Hệ thống sử dụng Amazon DynamoDB được tổ chức thành **23 bảng** dữ liệu phân bổ theo 6 cụm nghiệp vụ chặt chẽ, tối ưu hóa theo mô hình NoSQL Single/Multi-table, có chỉ mục thứ cấp (GSI) và tính năng tự động dọn dẹp (TTL).

---

## 1. Sơ đồ ERD Logic Toàn Diện

```mermaid
erDiagram
    B2B_COMPANIES ||--o{ B2B_USERS : "có nhân sự"
    B2B_COMPANIES ||--o{ CUSTOMER_WALLETS : "sở hữu ví sàn"
    B2B_COMPANIES ||--o{ B2B_TENDERS : "mở gói thầu B2B"
    B2B_COMPANIES ||--o{ B2B_ORDERS : "đặt hàng"
    B2B_COMPANIES ||--o{ SUPPORT_TICKETS : "gửi khiếu nại"
    B2B_COMPANIES ||--o{ CHAT_MESSAGES : "chat với shop"
    B2B_COMPANIES ||--o{ CUSTOMER_BEHAVIOR_EVENTS : "sinh tương tác tracking"

    SHOPS ||--o{ PRODUCTS_CATALOG : "sở hữu SKU"
    SHOPS ||--o{ SHOP_VOUCHERS : "phát hành voucher"
    SHOPS ||--o{ SHOP_SETTLEMENTS : "được đối soát 5%"
    SHOPS ||--o{ SHOP_NOTIFICATIONS : "nhận chuông báo đơn mới"
    SHOPS ||--o{ B2B_TENDERS : "nộp báo giá thầu"
    SHOPS ||--o{ CHAT_MESSAGES : "phản hồi tư vấn"

    PRODUCTS_CATALOG ||--o{ INVENTORY_STOCK : "quản lý tồn kho"
    PRODUCTS_CATALOG ||--o{ B2B_ORDER_ITEMS : "được mua"

    B2B_ORDERS ||--|{ B2B_ORDER_ITEMS : "bao gồm"
    B2B_ORDERS ||--o{ INVENTORY_RESERVATIONS : "giữ hàng Saga"
    B2B_ORDERS ||--o{ PAYMENT_TRANSACTIONS : "thanh toán VietQR/Net-30"
    B2B_ORDERS ||--o{ B2B_SHIPMENTS_INVOICES : "tách lô giao + hóa đơn VAT"
    B2B_ORDERS ||--o{ SAGA_EXECUTION_LOGS : "lưu vết Saga"
    B2B_ORDERS ||--o{ SHOP_SETTLEMENTS : "chia tiền đối soát"
    B2B_ORDERS ||--o{ SUPPORT_TICKETS : "khiếu nại sau bán"

    PLATFORM_VOUCHERS ||--o{ B2B_ORDERS : "áp mã giảm giá sàn"
    SHOP_VOUCHERS ||--o{ B2B_ORDERS : "áp mã giảm giá shop"
```

---

## 2. Bảng Danh Mục 23 Bảng DynamoDB & Chiến Lược Khóa

| Cụm nghiệp vụ | Tên bảng | Khóa chính (PK) | Khóa phân loại (SK) | Chỉ mục GSI | TTL |
|---|---|---|---|---|---|
| **1. Định danh & Cửa hàng** | `B2B_Companies` | `COMP#{companyId}` | `PROFILE` | GSI1: `tax_code` | |
| | `B2B_Users` | `COMP#{companyId}` | `USER#{userId}` | GSI1: `cognito_sub` | |
| | `Shops` | `SHOP#{shopId}` | `PROFILE` | GSI1: `status` | |
| **2. Danh mục & Đấu thầu** | `Products_Catalog` | `PROD#{productId}` | `SKU#{skuCode}` | GSI1: `shop_id`, GSI2: `category_id` | |
| | `Contract_Prices` | `COMP#{companyId}` | `CONTRACT#{shopId}#{skuCode}` | | |
| | `RFQ_Quotes` | `COMP#{companyId}` | `RFQ#{rfqId}` | GSI1: `shop_id#status` | |
| | `B2B_Tenders` | `TENDER#{tenderId}` | `META` hoặc `BID#{shopId}` | GSI1: `status#deadline` | |
| **3. Khuyến mãi, Ví & Chat** | `Platform_Vouchers` | `VOUCHER#{code}` | `RULE` | GSI1: `status#valid_until` | |
| | `Shop_Vouchers` | `SHOP#{shopId}` | `VOUCHER#{code}` | GSI1: `status` | |
| | `Customer_Wallets` | `COMP#{companyId}` | `WALLET` | | |
| | `Chat_Messages` | `CONV#{companyId}#{shopId}` | `MSG#{timestamp}` | GSI1: `is_read#created_at` | |
| **4. Đơn hàng & Đối soát** | `B2B_Orders` | `ORDER#{orderId}` | `META` | GSI1: `COMP#{companyId}` + `created_at` | |
| | `B2B_Order_Items` | `ORDER#{orderId}` | `ITEM#{shopId}#{skuCode}` | | |
| | `B2B_Shipments_Invoices`| `ORDER#{orderId}` | `SHIP#{shopId}#{shipId}` | GSI1: `shop_id` + `created_at` | |
| | `Shop_Settlements` | `SHOP#{shopId}` | `SETTLE#{orderId}` | GSI1: `status` | |
| **5. Saga & Kho vận** | `Inventory_Stock` | `SKU#{shopId}#{skuCode}` | `WAREHOUSE#{whId}` | | |
| | `Inventory_Reservations`| `ORDER#{orderId}` | `HOLD#{shopId}#{skuCode}` | GSI1: `status#expires_at` | `expires_at` |
| | `Payment_Transactions` | `ORDER#{orderId}` | `TXN#{txnId}` | GSI1: `company_id#status` | |
| | `Saga_Execution_Logs` | `SAGA#{sagaId}` | `STEP#{seq}#{stepName}` | GSI1: `ORDER#{orderId}` | |
| **6. An ninh, Hậu mãi & AI**| `Idempotency_Records` | `id` | `sort_key` | | `expiration` |
| | `Shop_Notifications` | `SHOP#{shopId}` | `NOTIF#{timestamp}` | GSI1: `is_read#created_at` | |
| | `Support_Tickets` | `TICKET#{ticketId}` | `META` | GSI1: `shop_id#status` | |
| | `Customer_Behavior_Events`| `COMP#{companyId}`| `EVT#{timestamp}#{skuCode}`| GSI1: `event_type#created_at` | `ttl_retention` |

---

## 3. Từ Điển Thuộc Tính Các Bảng Nâng Cao

### 3.1 `B2B_Tenders` (Đấu Thầu Ngược B2B)
- `pk`: `TENDER#{tenderId}`
- `sk`: `META` (cho thông tin gói thầu) hoặc `BID#{shopId}` (cho hồ sơ nộp giá của shop)
- `title` (String): Tiêu đề gói thầu (ví dụ: *"Cần cung cấp 300 ghế công thái học"*).
- `creator_company_id` (String): Công ty mở thầu.
- `target_qty` (Number): Số lượng cần mua.
- `max_budget` (Number): Ngân sách trần tối đa.
- `deadline` (Number): Thời hạn đóng thầu (Unix epoch giây).
- `bids_count` (Number): Số lượng shop đã vào nộp giá.
- `status` (String): `OPEN_BIDDING` $\rightarrow$ `EVALUATING` $\rightarrow$ `AWARDED` $\rightarrow$ `CLOSED`.
- Khi shop nộp giá (`sk = BID#{shopId}`):
  - `bid_price` (Number): Giá chào của shop.
  - `warranty_months` (Number): Thời gian bảo hành cam kết.
  - `delivery_days` (Number): Số ngày giao hàng cam kết.

### 3.2 `Customer_Wallets` (Ví Sàn & Hoàn Tiền Tức Thì)
- `pk`: `COMP#{companyId}`
- `sk`: `WALLET`
- `balance` (Number): Số dư khả dụng (VNĐ), được cộng tiền ngay khi Admin duyệt bồi thường khiếu nại.
- `reward_points` (Number): Điểm thưởng tích lũy từ các đơn hàng hoàn tất.
- `membership_tier` (String): `SILVER`, `GOLD`, `PLATINUM`.
- `version` (Number): Dùng Optimistic Lock khi trừ/cộng tiền ví.

### 3.3 `Platform_Vouchers` & `Shop_Vouchers` (Khuyến Mãi Đa Tầng)
- `pk`: `VOUCHER#{code}` (hoặc `SHOP#{shopId}`)
- `discount_type` (String): `PERCENT` (giảm theo %) hoặc `FIXED_AMOUNT` (giảm số tiền cố định).
- `discount_value` (Number): Giá trị giảm (ví dụ: 10% hoặc 50.000đ).
- `min_order_value` (Number): Giá trị đơn hàng tối thiểu để được áp dụng.
- `max_discount_cap` (Number): Số tiền giảm tối đa (ví dụ: giảm 10% tối đa 500.000đ).
- `usage_limit` (Number): Tổng số lượt mã có thể sử dụng.
- `used_count` (Number): Số lượt đã dùng (kiểm tra điều kiện `used_count < usage_limit`).

### 3.4 `B2B_Shipments_Invoices` (Giao Vận & Bằng Chứng Ảnh POD)
- `order_id` (String): Mã đơn hàng.
- `shop_id` (String): Cửa hàng phát hành lô giao.
- `shipment_id` (String): Mã vận đơn.
- `status` (String): `PACKING` $\rightarrow$ `IN_TRANSIT` $\rightarrow$ `DELIVERED`.
- `pod_image_url` (String): URL ảnh chụp bằng chứng giao hàng (Proof of Delivery) có chữ ký khách hàng lưu trên S3.
- `invoice_number` (String): Số hóa đơn GTGT điện tử (ví dụ: `HD-ANPHAT-2026-089`).
- `invoice_pdf_url` (String): Đường dẫn file PDF hóa đơn tài chính.

### 3.5 `Chat_Messages` (In-App Chat Khách - Shop)
- `pk`: `CONV#{companyId}#{shopId}`
- `sk`: `MSG#{timestamp}`
- `sender_id` (String): ID người gửi (`BUYER` hoặc `SHOP`).
- `message_text` (String): Nội dung tin nhắn tư vấn.
- `attachment_url` (String, tùy chọn): Ảnh sản phẩm hoặc tài liệu kỹ thuật gửi kèm.
- `is_read` (Boolean): Trạng thái xem tin nhắn.

---

## 4. Các Mẫu Truy Cập Dữ Liệu Tối Ưu (Access Patterns)

| # | Câu hỏi nghiệp vụ | Bảng & Chỉ mục truy vấn | Phương thức DynamoDB |
|---|---|---|---|
| **AP1** | Lấy danh mục sản phẩm của 1 shop | `Products_Catalog` (GSI1: `shop_id`) | Query |
| **AP2** | Quét nhanh quota Flash Sale còn lại | `ElastiCache Redis` $\rightarrow$ `Inventory_Stock` | In-Memory GET |
| **AP3** | Giữ kho nguyên tử toàn bộ SKU của 3 shop | `Inventory_Stock` + `Inventory_Reservations` | `TransactWriteItems` có điều kiện |
| **AP4** | Kiểm tra trùng lặp request checkout | `Idempotency_Records` | `PutItem` với `attribute_not_exists(id)` |
| **AP5** | Cửa hàng kiểm tra chuông báo đơn mới chưa đọc | `Shop_Notifications` (GSI1: `is_read#created_at`) | Query `is_read = false` |
| **AP6** | Khách hàng lấy thông tin mã VietQR động | `Payment_Transactions` | `GetItem` (`ORDER#{id}`, `TXN#{id}`) |
| **AP7** | Khách xem tiến độ các lô giao của từng shop | `B2B_Shipments_Invoices` | Query `ORDER#{id}` bắt đầu bằng `SHIP#` |
| **AP8** | Lấy danh sách hồ sơ chào thầu của gói thầu B2B | `B2B_Tenders` | Query `TENDER#{id}` bắt đầu bằng `BID#` |
| **AP9** | Lịch sử chat giữa công ty và 1 shop | `Chat_Messages` | Query `CONV#{comp}#{shop}` sắp xếp timestamp |
| **AP10**| Admin truy vấn báo cáo doanh thu Data Lake | `Amazon Athena` trên S3 Data Lake | SQL `SELECT SUM(...) FROM parquet_orders` |
