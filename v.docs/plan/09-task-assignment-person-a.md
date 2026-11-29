# 09 — Bản Phân Công Nhiệm Vụ & Hướng Dẫn Thực Hiện: NGƯỜI A
## (Core Marketplace & Cloud Transactions Lead)

---

## 1. Thông Tin Chung & Định Vị Vai Trò

- **Họ tên thành viên:** [Điền tên Người A]
- **Chức danh đảm nhiệm:** Kỹ Sư Trưởng Giao Dịch Sàn & Điều Phối Đám Mây (*Core Marketplace & Cloud Transactions Lead*).
- **Tỷ trọng đóng góp:** **50% khối lượng toàn bộ đồ án**.
- **Mục tiêu cốt lõi:**
  - *Về Thương mại điện tử:* Xây dựng thành công bộ khung vận hành sàn TMĐT đa nhà cung cấp (3 Shop chủ lực), giỏ hàng đa shop gom đơn 1 lần thanh toán, thanh toán VietQR động chuẩn ngân hàng, chuông báo đơn mới tức thời cho cửa hàng, phân rã lô giao và xuất hóa đơn GTGT riêng từng shop.
  - *Về Điện toán đám mây:* Làm chủ hoàn toàn kỹ thuật điều phối giao dịch phân tán **Saga Orchestration (AWS Step Functions)**, giải quyết triệt để bài toán **chống bán âm kho (Optimistic Concurrency Control)**, tính lũy thừa (**Idempotency**) và cơ chế phục hồi sự cố tự động với **Amazon SQS Dead-Letter Queue (DLQ)**.

---

## 2. Bức Tranh Toàn Cảnh Dự Án & Vị Trí Của Người A

Trong hệ sinh thái OfficeHub B2B:
- **Người A** chịu trách nhiệm xây dựng **Trục xương sống giao dịch (Transaction Spine)**: từ lúc khách duyệt hàng, chọn hàng của nhiều shop, kiểm tra MOQ/giá bậc thang, gửi yêu cầu phê duyệt nội bộ PR, kích hoạt Saga giữ kho, quét VietQR, bắn chuông báo cho shop, tách lô giao hàng và xuất hóa đơn GTGT.
- **Người B** chịu trách nhiệm xây dựng **Hệ sinh thái mở rộng & Hạ tầng dữ liệu lớn (Ecosystem & Big Data/AI)**: Voucher đa tầng, Flash Sale tải cao, Ví sàn hoàn tiền, Đấu thầu ngược B2B, Chat trực tiếp, EventBridge Event Bus, Caching Redis, S3 Data Lake + Athena SQL, WAF bảo mật và Màn hình Admin sàn.

```
       ┌────────────────────────────────────────────────────────┐
       │                 NGƯỜI A: XƯƠNG SỐNG GIAO DỊCH          │
       ├────────────────────────────────────────────────────────┤
       │ • Danh mục & Gian hàng 3 Shop                          │
       │ • Giỏ hàng đa shop & Tính giá 4 bậc                    │
       │ • Phê duyệt nội bộ PR (auto_approve_limit)             │
       │ • Step Functions Saga Orchestration (T0 -> T5, C3->C1) │
       │ • Khóa lạc quan chống âm kho (Optimistic Lock)         │
       │ • Cổng thanh toán VietQR động chuẩn Vietcombank        │
       │ • Chuông báo Realtime đơn mới cho 3 Shop 🔔            │
       │ • Tách lô giao & Xuất Hóa đơn GTGT riêng từng shop     │
       │ • Đối soát doanh thu sàn trừ 5% hoa hồng               │
       │ • Tự phục hồi lỗi: SQS Dead-Letter Queue + SNS         │
       └────────────────────────────────────────────────────────┘
```

---

## 3. Danh Mục Trách Nhiệm Chi Tiết (Deliverables) Của Người A

### 3.1 Các Bảng Cơ Sở Dữ Liệu DynamoDB Sở Hữu (12 Bảng)
Người A thiết kế, tạo bảng, định nghĩa PK/SK/GSI và quản lý dữ liệu cho 12 bảng sau:
1. `B2B_Companies`: Quản lý hồ sơ công ty, trạng thái KYB, hạn mức công nợ `credit_limit`, `locked_credit`, `used_credit`, `version`.
2. `B2B_Users`: Quản lý tài khoản, ánh xạ `cognito_sub`, phân quyền RBAC và `auto_approve_limit`.
3. `Shops`: Quản lý thông tin 3 Shop (`SHOP-ANPHAT`, `SHOP-MINHLONG`, `SHOP-HOANGGIA`), trạng thái `ACTIVE`/`SUSPENDED`, hoa hồng sàn 5%.
4. `Products_Catalog`: 10 SKU chính, quy định MOQ, bước nhảy số lượng, bảng giá chiết khấu bậc thang (`tiered_prices`), thuế suất VAT.
5. `Contract_Prices`: Hợp đồng khung giá ưu tiên mức 2 giữa công ty và shop.
6. `RFQ_Quotes`: Báo giá cá nhân hóa theo yêu cầu.
7. `Inventory_Stock`: Tồn kho phân bổ theo kho (`WH-HCM`, `WH-HN`), thuộc tính `version` phục vụ khóa lạc quan.
8. `Inventory_Reservations`: Phiếu giữ kho của Saga (bật TTL tự hủy trên trường `expires_at`).
9. `B2B_Orders`: Bảng đơn hàng tổng thể, lưu trạng thái `order_status`, tổng tiền, `saga_execution_arn`.
10. `B2B_Order_Items`: Chi tiết từng dòng hàng kèm `shop_id` để phục vụ phân rã lô giao.
11. `Payment_Transactions`: Quản lý giao dịch thanh toán VietQR động (`vietqr_url`, memo `DH-xxx`, STK, trạng thái).
12. `Saga_Execution_Logs`: Lưu vết chi tiết từng bước thực thi Saga (dữ liệu cho Saga Inspector).

---

### 3.2 Bộ Điều Phối Đám Mây Saga Orchestrator (AWS Step Functions)
Người A xây dựng toàn bộ máy trạng thái `CheckoutSaga` (file `statemachine/checkout_saga.asl.json`) và 9 hàm AWS Lambda xử lý từng bước:
- **T0 — `ValidateOrderInput`**: Kiểm tra tính hợp lệ của đơn: tài khoản đã `VERIFIED` KYB, shop đang `ACTIVE`, số lượng thỏa mãn `qty >= moq` và đúng bội số `order_increment`.
- **T1 — `CreatePendingOrder`**: Tạo đơn hàng ở trạng thái khóa ngữ nghĩa `PENDING_SAGA`.
- **T2 — `HoldInventoryItems`**: Gọi `TransactWriteItems` giữ kho nguyên tử cho toàn bộ SKU của cả 3 shop. Dùng `ConditionExpression` kiểm tra `available_qty >= :q AND version = :ver`.
- **T3 — `ProcessPaymentOrVietQR` (Điểm trục - Pivot Step)**: Xử lý khóa công nợ Net-30 hoặc sinh mã VietQR động chờ khách quét.
- **T4 — `CreateShipmentOrders`**: Tách đơn hàng cha thành các lô giao riêng biệt cho từng shop tương ứng.
- **T5 — `ConfirmOrderAndNotify`**: Chuyển trạng thái đơn thành `CONFIRMED`, đổi phiếu giữ kho sang `COMMITTED`, kích hoạt chuông báo cho 3 shop.
- **C3 — `RefundOrUnlockCredit` (Bù trừ T3)**: Mở khóa công nợ Net-30 hoặc hoàn tiền.
- **C2 — `ReleaseInventoryHold` (Bù trừ T2)**: Nhả kho hàng của cả 3 shop trở về nguyên trạng ban đầu.
- **C1 — `CancelOrder` (Bù trừ T1)**: Hủy đơn hàng, chuyển trạng thái sang `CANCELLED_COMPENSATED`.
- **Xử lý sự cố nghiêm trọng**: Nếu bù trừ thất bại, tự động chuyển đơn sang `MANUAL_RECOVERY_REQUIRED` và đẩy message vào **Amazon SQS DLQ**.

---

### 3.3 Các REST API Handlers Phụ Trách (Backend Lambda)
Người A viết mã nguồn cho các endpoint trong thư mục `src/api/` và `src/saga/`:
1. `GET /products`: Trả về danh sách sản phẩm kèm giá đã giải quyết tự động (`resolvedPrice`).
2. `POST /carts/price`: Tính toán tổng tiền giỏ hàng đa shop, kiểm tra MOQ và tính chiết khấu bậc thang.
3. `POST /purchase-requests`: Tạo yêu cầu mua hàng PR khi vượt ngưỡng duyệt.
4. `POST /purchase-requests/{id}/approve`: APPROVER duyệt PR, kích hoạt Step Functions.
5. `POST /orders/checkout`: Endpoint chốt đơn hàng, áp dụng `Idempotency-Key` và khởi chạy Step Functions Saga.
6. `GET /orders/{id}/vietqr`: Lấy thông tin mã VietQR động (STK, số tiền, memo tự động).
7. `POST /orders/{id}/confirm-transfer`: Xác nhận đã chuyển khoản ngân hàng (cập nhật bước T3).
8. `GET /shops/{shopId}/notifications`: **API chuông báo Realtime đơn mới cho Cửa hàng**.
9. `PATCH /shops/{shopId}/shipments/{shipId}/status`: Cửa hàng cập nhật trạng thái `PACKING` $\rightarrow$ `IN_TRANSIT`.
10. `POST /shops/{shopId}/shipments/{shipId}/deliver`: Cửa hàng bấm giao thành công $\rightarrow$ Tự động sinh Hóa đơn GTGT riêng và tính đối soát 5%.
11. `GET /shops/{shopId}/settlements`: Xem doanh thu sau trừ hoa hồng sàn của shop.
12. `GET /sagas/{orderId}/trace`: Lấy vết thực thi của từng bước Saga phục vụ màn hình Saga Inspector.

---

### 3.4 Các Màn Hình Giao Diện UI Phụ Trách (7 Màn Hình)
Người A chịu trách nhiệm giao diện, luồng UX và kết nối API cho 7 màn hình sau:
1. **Trang Chủ Danh Mục & Tìm Kiếm Cơ Bản**: Hiển thị sản phẩm của cả 3 shop, lọc theo ngành hàng, hiển thị giá gốc và giá bậc thang.
2. **Gian Hàng Cửa Hàng (Storefront)**: Trang riêng của từng shop (An Phát / Minh Long / Hoàng Gia).
3. **Chi Tiết Sản Phẩm & Kiểm Tra MOQ**: Hiển thị bảng giá bậc thang, kiểm tra số lượng mua tối thiểu và bước nhảy.
4. **Giỏ Hàng Đa Shop**: Gom nhóm sản phẩm theo từng shop, hiển thị tiền hàng từng shop, tiền VAT và tổng đơn.
5. **Thanh Toán & Bảng Quét Mã VietQR Động**: Form nhập địa chỉ, bảng mã VietQR chuẩn Vietcombank có nút copy STK/tiền/memo và nút xác nhận đã chuyển.
6. **Hộp Thư Phê Duyệt PR**: Dành cho `APPROVER` xem xét các đơn hàng vượt hạn mức nội bộ và bấm duyệt.
7. **Cổng Cửa Hàng — Quản Lý Đơn Hàng & Chuông Báo 🔔**: Màn hình của Shop có chuông reo và popup khi có đơn mới, nút bấm cập nhật đóng gói và bàn giao vận chuyển.

---

## 4. Điểm Giao Tiếp & Hợp Đồng Tích Hợp Với Người B (Integration Contracts)

Để làm việc song song không bị phụ thuộc và không bị xung đột mã nguồn:

1. **Hợp đồng tính Khuyến Mãi (Voucher Integration)**:
   - Trong hàm `POST /carts/price` và bước `T0 ValidateOrderInput` của Người A: Người A sẽ gọi module `pricing.apply_vouchers(cart, voucher_codes)` do Người B cung cấp để trừ tiền giảm giá sàn và shop.
2. **Hợp đồng Bắn Sự Kiện (EventBridge Event Contract)**:
   - Tại bước T5 (`ConfirmOrderAndNotify`) của Saga: Người A bắn sự kiện `officehub.order.confirmed` kèm payload `{ orderId, companyId, shopIds, totalAmount }` lên Amazon EventBridge. Người B sẽ viết Event Rule để lắng nghe sự kiện này phục vụ việc stream dữ liệu sang S3 Data Lake và cập nhật CDP.
3. **Hợp đồng Thanh Toán & Hoàn Tiền Ví Sàn (Wallet Contract)**:
   - Tại bước T3: Nếu khách chọn `paymentMethod = "WALLET"`, Người A gọi module ví của Người B để trừ số dư.
   - Tại bước C3 (`RefundOrUnlockCredit`): Nếu đơn bị hủy, Người A gọi hàm hoàn tiền ví của Người B để cộng lại số dư cho khách.
4. **Hợp đồng Đấu Thầu Ngược B2B (Tender to Order Contract)**:
   - Khi Người B hoàn tất việc trao thầu (`award_tender`), Người B sẽ gọi API `POST /orders/checkout` của Người A để tạo đơn hàng chính thức với giá thầu đã chốt.

---

## 5. Lộ Trình Triển Khai Chi Tiết Của Người A (Sprint Plan)

- **Giai đoạn 1 (Tuần 1): Cơ sở dữ liệu & Quy tắc nghiệp vụ cốt lõi**:
  - Tạo 12 bảng DynamoDB (đặt tiền tố `oh-dev-`).
  - Viết module `src/common/moq.py` và `src/common/pricing.py` (tính giá 4 bậc, kiểm tra MOQ).
  - Viết script nạp dữ liệu mẫu seed data cho 3 shop, 10 SKU, tồn kho và công ty mua.
- **Giai đoạn 2 (Tuần 2): Xây dựng Saga Step Functions & VietQR**:
  - Viết file ASL `checkout_saga.asl.json` cho Step Functions.
  - Viết 9 Lambda functions cho các bước thuận T0 $\rightarrow$ T5 và bù trừ C3 $\rightarrow$ C1.
  - Viết module sinh mã VietQR động theo chuẩn Vietcombank (`vietqr.io`).
  - Tích hợp Optimistic Locking chống bán âm kho và Powertools Idempotency.
- **Giai đoạn 3 (Tuần 3): API Đơn Hàng & Chuông Báo Realtime**:
  - Viết các API checkout, đơn hàng, lô giao và xuất hóa đơn GTGT.
  - Xây dựng cơ chế chuông báo Realtime đơn mới cho 3 shop.
  - Viết API đối soát hoa hồng sàn 5% (`Shop_Settlements`).
- **Giai đoạn 4 (Tuần 4): Frontend 7 Màn Hình & Kiểm Thử Kịch Bản 1, 2, 4**:
  - Xây dựng 7 màn hình giao diện của Người A.
  - Chạy kịch bản thực nghiệm 1 (Happy Path đa shop).
  - Chạy kịch bản thực nghiệm 2 (Lỗi thanh toán rollback T3 $\rightarrow$ C2 $\rightarrow$ C1).
  - Dùng k6 bắn 20 request đồng thời kiểm chứng tranh chấp tồn kho (Kịch bản 4).

---

## 6. Kịch Bản Thuyết Trình & Trả Lời Của Người A Khi Bảo Vệ

Khi đứng trước Hội đồng chấm điểm, Người A sẽ đại diện nhóm trình bày các phần sau:

### Lời thoại mở đầu phần kỹ thuật của Người A:
> *"Kính thưa quý thầy cô, em là [Tên Người A]. Em phụ trách mảng Giao Dịch Sàn Đa Cửa Hàng và Kiến Trúc Điều Phối Giao Dịch Phân Tán Saga trên AWS.  
> Thách thức lớn nhất trong một sàn TMĐT đa shop là: Khi một đơn hàng chứa hàng của 3 shop khác nhau, làm sao chúng ta đảm bảo giao dịch diễn ra nguyên tử (all-or-nothing)? Nếu một shop hết hàng hoặc khách hủy thanh toán VietQR thì làm sao nhả kho đồng loạt mà không bị mất dữ liệu? Sau đây em xin chứng minh cách hệ thống giải quyết vấn đề này qua Step Functions và Optimistic Locking..."*

### Thứ tự thao tác Demo của Người A:
1. Mở màn hình Khách hàng: Chọn 60 thùng Giấy A4 (Shop An Phát), 2 hộp mực HP (Shop Minh Long), 3 ghế Ergo (Shop Hoàng Gia).
2. Chỉ cho thầy cô thấy giỏ hàng gom nhóm rõ ràng theo 3 shop, tổng tiền được tính tự động có VAT.
3. Bấm Checkout $\rightarrow$ Hiện mã **VietQR chuẩn Vietcombank**.
4. Mở song song màn hình Shop An Phát: **Chuông reo 🔔**, popup nhận đơn hiện lên ngay lập tức.
5. Mở màn hình **Saga Inspector**: Cho thầy cô xem đồ thị Step Functions xanh lá cây từ T0 đến T5.
6. Chạy kịch bản k6 tranh chấp 5 hộp mực: Chứng minh 20 request chỉ có 2 đơn thành công, tồn kho còn 1, **tuyệt đối không âm**.

### Câu hỏi Người A sẽ đứng ra trả lời phản biện:
- *Câu hỏi:* "Tại sao không dùng Transaction của Database mà phải dùng Saga?"
  - *Người A trả lời:* "Dạ thưa thầy cô, vì hệ thống là sàn đa shop phân tán. Mỗi shop có thể có kho hàng và logistics độc lập, đồng thời liên kết với cổng ngân hàng VietQR. Database transaction truyền thống sẽ giữ khóa xuyên mạng rất lâu, gây nghẽn I/O khi mạng chập chờn. Saga sử dụng chuỗi giao dịch cục bộ và hành động bù trừ (Compensating Actions), giúp hệ thống đạt tính nhất quán cuối cùng mà không làm nghẽn hệ thống."
- *Câu hỏi:* "Nếu khách bấm nút Đặt hàng 3 lần liên tiếp thì sao?"
  - *Người A trả lời:* "Dạ, em sử dụng cơ chế Idempotency với Idempotency-Key lưu trong bảng `Idempotency_Records` có TTL. Lần bấm đầu tiên xử lý giao dịch; hai lần bấm tiếp theo phát hiện key đã tồn tại sẽ trả về kết quả cũ ngay lập tức mà không trừ kho lần thứ hai."
