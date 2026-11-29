# 04 — Đặc tả API toàn diện

- Base URL: `https://{api-id}.execute-api.ap-southeast-1.amazonaws.com/api/v1`
- Xác thực: Header `Authorization: Bearer <Cognito JWT>` (trừ webhook công khai)
- Định dạng: JSON, UTF-8
- Tiền tệ: VNĐ (số nguyên, không thập phân)

---

## 1. Bảng Tổng Hợp Tất Cả Các Endpoint

| Nhóm nghiệp vụ | Method + Path | Vai trò | Mô tả chức năng |
|---|---|---|---|
| **Định danh & KYB** | `POST /companies/kyb` | `COMP_ADMIN` | Gửi hồ sơ pháp lý doanh nghiệp |
| | `PATCH /admin/companies/{id}/credit` | `PLATFORM_ADMIN` | Duyệt KYB, cấp hạn mức và ngày thanh toán Net-30 |
| | `POST /companies/{id}/users` | `COMP_ADMIN` | Tạo nhân viên, phân quyền và hạn mức duyệt `auto_approve_limit` |
| **Cửa hàng** | `POST /shops` | Đã đăng nhập | Đăng ký mở shop |
| | `PATCH /admin/shops/{shopId}` | `PLATFORM_ADMIN` | Duyệt shop (`ACTIVE`/`SUSPENDED`), cấu hình hoa hồng 5% |
| | `GET /shops` / `GET /shops/{shopId}` | Mọi người | Danh sách shop / Gian hàng riêng |
| | `PUT /shops/{shopId}/inventory/{sku}`| `SHOP_OWNER` | Cập nhật số lượng kho (Optimistic Concurrency Control) |
| **Sản phẩm & Giá** | `GET /products` | Mọi người | Danh sách sản phẩm kèm giá đã giải quyết (`resolvedPrice`) |
| | `POST /shops/{shopId}/products` | `SHOP_OWNER` | Thêm / sửa SKU, MOQ, bảng giá chiết khấu bậc thang |
| | `POST /carts/price` | Mọi người | Tính giá giỏ hàng đa shop và xem trước chiết khấu |
| **Khuyến mãi & Flash Sale** | `GET /vouchers` | Mọi người | Lấy danh sách voucher sàn và voucher shop khả dụng |
| | `POST /shops/{shopId}/vouchers` | `SHOP_OWNER` | Cửa hàng tạo voucher giảm giá riêng của shop mình |
| | `GET /flash-sales/active` | Mọi người | Danh sách sản phẩm Flash Sale đang diễn ra kèm đồng hồ đếm ngược |
| **Ví sàn & Điểm thưởng**| `GET /wallet/balance` | Khách hàng | Xem số dư ví OfficeHub, điểm tích lũy và hạng thành viên |
| | `POST /wallet/pay` | Khách hàng | Thanh toán đơn hàng bằng số dư ví sàn |
| **Đấu thầu B2B** | `POST /tenders` | Khách hàng | Mở gói thầu mua số lượng lớn |
| | `GET /tenders` / `GET /tenders/{id}` | Mọi người | Danh sách gói thầu / Chi tiết gói thầu |
| | `POST /tenders/{id}/bid` | `SHOP_OWNER` | Cửa hàng nộp hồ sơ chào giá thầu cạnh tranh |
| | `POST /tenders/{id}/award` | Khách hàng | Chốt trao thầu cho shop chiến thắng |
| **In-App Chat** | `GET /chat/conversations` | Khách / Shop | Lấy danh sách các cuộc hội thoại tư vấn |
| | `POST /chat/messages` | Khách / Shop | Gửi tin nhắn trao đổi thời gian thực |
| **Chuông báo Realtime** | `GET /shops/{shopId}/notifications` | `SHOP_OWNER` | **Lấy chuông báo đơn mới 🔔** |
| | `PATCH /notifications/{id}/read` | `SHOP_OWNER` | Đánh dấu đã đọc chuông báo |
| **Đặt hàng & VietQR** | `POST /orders/checkout` | `REQUESTER`, `APPROVER` | Khởi chạy Saga chốt đơn đa shop (Idempotency) |
| | `GET /orders/{id}/vietqr` | Mọi người | Lấy thông tin mã VietQR động (STK, Số tiền, Memo `DH-xxx`) |
| | `POST /orders/{id}/confirm-transfer` | Khách hàng | Nút "Xác nhận đã chuyển khoản" cập nhật T3 |
| | `POST /webhooks/payment` | Công khai (Ký số) | Webhook ngân hàng xác nhận tiền đã vào tài khoản |
| **Giao hàng & Hóa đơn** | `PATCH /shops/{shopId}/shipments/{shipId}/status` | `SHOP_OWNER` | Chuyển trạng thái `PACKING` $\rightarrow$ `IN_TRANSIT` |
| | `POST /shops/{shopId}/shipments/{shipId}/deliver` | `SHOP_OWNER` | Xác nhận giao thành công, tải ảnh POD, xuất Hóa đơn GTGT |
| **Đối soát tài chính** | `GET /shops/{shopId}/settlements` | `SHOP_OWNER`, Admin | Xem doanh thu sau khi trừ hoa hồng sàn 5% |
| | `POST /admin/settlements/{id}/payout` | `PLATFORM_ADMIN` | Admin duyệt giải ngân chuyển tiền cho shop |
| **Hậu mãi & Khiếu nại** | `POST /orders/{id}/reviews` | Khách hàng | Đánh giá 1–5 sao sản phẩm sau khi dùng |
| | `POST /orders/{id}/support-tickets` | Khách hàng | Gửi Ticket khiếu nại (báo hàng vỡ, thiếu, lỗi) |
| | `GET /support-tickets` | Khách, Shop, Admin | Danh sách ticket khiếu nại |
| | `PATCH /admin/support-tickets/{id}/resolve` | `PLATFORM_ADMIN` | Trọng tài phân xử (duyệt hoàn tiền vào ví khách) |
| **AI & Phân tích (CDP)** | `POST /analytics/events` | Frontend | Gửi sự kiện tracking hành vi (`VIEW`, `SEARCH`, `ADD_CART`) |
| | `GET /recommendations/for-you` | Khách hàng | Gợi ý sản phẩm cá nhân hóa |
| | `GET /recommendations/frequently-bought-together` | Mọi người | Gợi ý combo liên shop (Cross-shop bundles) |
| | `POST /ai/search` | Mọi người | Tìm kiếm thông minh theo ngôn ngữ tự nhiên |
| | `POST /ai/procurement-copilot` | Khách hàng | Trợ lý AI lên combo tối ưu ngân sách từ 3 shop |
| **Saga & Cloud Ops** | `GET /sagas/{orderId}/trace` | Chủ đơn, Admin | Truy vết tiến độ từng bước Saga |
| | `POST /admin/demo/fault-injection` | `PLATFORM_ADMIN` | Bật/tắt công tắc tiêm lỗi (`DEMO_MODE`) |
| | `POST /admin/analytics/athena-query` | `PLATFORM_ADMIN` | Chạy câu lệnh SQL phân tích dữ liệu lớn trên S3 Data Lake |

---

## 2. Chi Tiết Payload Các Endpoint Mở Rộng

### 2.1 `POST /tenders` (Mở Gói Thầu B2B)
Request:
```json
{
  "title": "Cần trang bị 300 ghế công thái học cho văn phòng mới tại Hà Nội",
  "category": "FURNITURE",
  "targetQty": 300,
  "maxBudget": 800000000,
  "deliveryDeadline": "2026-12-25",
  "requirements": "Ghế lưới công thái học, có tựa đầu, bánh xe chống ồn, bảo hành tối thiểu 2 năm"
}
```

Response `201 Created`:
```json
{
  "tenderId": "TND-2026-001",
  "status": "OPEN_BIDDING",
  "message": "Gói thầu đã được mở công khai cho các nhà cung cấp trên sàn nộp giá chào."
}
```

---

### 2.2 `POST /tenders/{id}/bid` (Shop Nộp Giá Chào Thầu)
Request:
```json
{
  "bidUnitPrice": 2400000,
  "totalBidAmount": 720000000,
  "warrantyMonths": 36,
  "deliveryDays": 10,
  "note": "Shop Hoàng Gia cam kết hàng nhập khẩu chính hãng, bảo hành tận nơi 3 năm."
}
```

Response `200 OK`:
```json
{
  "bidId": "BID-SHOP-HOANGGIA",
  "status": "SUBMITTED",
  "message": "Hồ sơ chào thầu đã được gửi thành công."
}
```

---

### 2.3 `POST /shops/{shopId}/shipments/{shipId}/deliver` (Giao Hàng Kèm Ảnh POD)
Request:
```json
{
  "podImageUrl": "https://s3.ap-southeast-1.amazonaws.com/officehub-pod/POD-O1001-HG.jpg",
  "receiverName": "Nguyễn Văn A (Thủ kho)",
  "deliveredNotes": "Đã bàn giao đủ 3 ghế, khách đã nghiệm thu không trầy xước"
}
```

Response `200 OK`:
```json
{
  "shipmentId": "SHIP-SHOP-HOANGGIA-01",
  "status": "DELIVERED",
  "invoiceNumber": "HD-HOANGGIA-2026-0042",
  "invoicePdfUrl": "https://s3.ap-southeast-1.amazonaws.com/officehub-invoices/INV-O1001-HG.pdf",
  "settlement": {
    "grossAmount": 8700000,
    "commissionAmount": 522000,
    "netPayout": 8178000,
    "status": "READY"
  }
}
```

---

### 2.4 `POST /admin/analytics/athena-query` (Truy Vấn Serverless SQL Data Lake)
Request:
```json
{
  "query": "SELECT shop_id, COUNT(order_id) as total_orders, SUM(total_amount) as revenue FROM parquet_orders WHERE created_date >= '2026-11-01' GROUP BY shop_id;"
}
```

Response `200 OK`:
```json
{
  "queryExecutionId": "ath-exec-7882190",
  "executionTimeMs": 340,
  "dataScannedMb": 1.8,
  "results": [
    { "shop_id": "SHOP-ANPHAT",   "total_orders": 142, "revenue": 182400000 },
    { "shop_id": "SHOP-MINHLONG", "total_orders": 98,  "revenue": 215600000 },
    { "shop_id": "SHOP-HOANGGIA", "total_orders": 65,  "revenue": 340900000 }
  ]
}
```
