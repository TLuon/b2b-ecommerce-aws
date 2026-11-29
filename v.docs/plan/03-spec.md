# 03 — Đặc tả yêu cầu toàn diện (SPEC)

## 1. Ma Trận Phân Quyền Người Dùng (RBAC Matrix)

| Vai trò | Mã quyền | Cổng truy cập | Trách nhiệm & Quyền hạn chính |
|---|---|---|---|
| **Người mua sắm** | `REQUESTER` | Buyer Mall | Tìm kiếm AI, săn voucher, thêm giỏ đa shop, quét VietQR, dùng ví sàn, chat với shop, tạo thầu B2B, đánh giá 5 sao, gửi ticket khiếu nại. |
| **Quản lý phê duyệt** | `APPROVER` | Buyer Mall | Xem và phê duyệt các yêu cầu mua sắm (PR) vượt ngân sách của nhân viên cấp dưới trước khi chạy Saga. |
| **Kế toán doanh nghiệp** | `ACCOUNTANT` | Buyer Mall | Theo dõi hạn mức công nợ Net-30, tải bảng kê hóa đơn GTGT điện tử của các shop, đối chiếu chứng từ thuế. |
| **Quản trị doanh nghiệp** | `COMP_ADMIN` | Buyer Mall | Đăng ký hồ sơ pháp lý KYB, tạo tài khoản nhân viên, phân quyền phòng ban và cấu hình hạn mức duyệt `auto_approve_limit`. |
| **Chủ shop / Nhân sự shop**| `SHOP_OWNER` | Seller Center | **Nhận chuông báo đơn mới 🔔**, xác nhận đơn, đóng gói, bàn giao vận đơn kèm ảnh POD, phát hành voucher shop, nộp giá thầu B2B, chat tư vấn, đối soát doanh thu sau trừ hoa hồng 5%. |
| **Quản trị viên toàn sàn** | `PLATFORM_ADMIN` | Platform Admin | Duyệt mở shop, đình chỉ shop, duyệt hồ sơ KYB, cấu hình voucher sàn, quyết toán giải ngân cho shop, trọng tài xử lý khiếu nại (hoàn tiền ví), giám sát đồ thị Saga, chạy truy vấn Athena Data Lake, bật/tắt công tắc tiêm lỗi. |

---

## 2. Danh Mục Yêu Cầu Chức Năng Chi Tiết (Functional Requirements)

### 2.1 Nghiệp vụ Cốt Lõi B2B & Phê Duyệt Nội Bộ
- **FR-01**: Đăng ký doanh nghiệp với Mã số thuế duy nhất, tên pháp nhân, giấy phép kinh doanh.
- **FR-02**: Tài khoản mới khởi tạo ở trạng thái `PENDING_KYB`: chỉ được xem sản phẩm, bị chặn thanh toán và chặn đấu thầu.
- **FR-03**: Quản trị sàn duyệt KYB sang `VERIFIED`, cấp hạn mức công nợ `credit_limit` và kỳ hạn trả chậm Net-30.
- **FR-04**: `COMP_ADMIN` tạo nhân viên, gán vai trò và cài đặt hạn mức duyệt tự động `auto_approve_limit`.
- **FR-05**: Đơn hàng vượt hạn mức tự động chuyển sang trạng thái PR `PENDING_INTERNAL_APPROVAL`. Chỉ khi `APPROVER` duyệt thì hệ thống mới kích hoạt Step Functions Saga (tránh khóa kho oan trong thời gian chờ duyệt).

### 2.2 Quản Lý Cửa Hàng & Chuông Báo Realtime
- **FR-10**: Quản trị thông tin 3 Cửa hàng chính (`SHOP-ANPHAT`, `SHOP-MINHLONG`, `SHOP-HOANGGIA`), tỷ lệ hoa hồng riêng từng shop.
- **FR-11**: Cửa hàng bị `SUSPENDED` thì toàn bộ SKU của shop bị ẩn và không thể thêm vào giỏ hàng.
- **FR-12**: Quản lý tồn kho theo kho (`WH-HCM`, `WH-HN`) sử dụng Optimistic Locking (`version`).
- **FR-13**: **Chuông báo Realtime đơn mới**: Ngay khi khách đặt đơn có chứa hàng của shop, hệ thống kích hoạt chuông reo và popup thông báo đơn mới trên màn hình Shop.

### 2.3 Danh Mục, Giá 4 Bậc, Giỏ Hàng Đa Shop & Thanh Toán VietQR
- **FR-20**: Giỏ hàng gom sản phẩm từ cả 3 shop, hiển thị phân nhóm rõ ràng theo từng gian hàng.
- **FR-21**: Kiểm tra nghiêm ngặt số lượng đặt: `qty >= moq` và `(qty - moq) % order_increment == 0`.
- **FR-22**: Giải quyết giá tự động theo 4 cấp ưu tiên: Báo giá RFQ/Thầu $\rightarrow$ Hợp đồng khung $\rightarrow$ Giá bậc thang $\rightarrow$ Giá gốc.
- **FR-23**: **Thanh toán VietQR động**: Tự động sinh mã QR chuẩn Vietcombank chứa STK, số tiền chính xác và memo `DH {orderId}`.
- **FR-24**: Bảng thanh toán có nút sao chép STK, số tiền, nội dung chuyển khoản và nút xác nhận đã chuyển.
- **FR-25**: Hỗ trợ thanh toán Công nợ Net-30: Kiểm tra điều kiện `available_credit >= total_amount`.
- **FR-26**: Mọi yêu cầu checkout bắt buộc có `Idempotency-Key` chống trừ tiền/trừ kho lặp.

### 2.4 Khuyến Mãi Đa Tầng & Flash Sale Giờ Vàng
- **FR-30**: Hỗ trợ áp dụng đồng thời **Voucher của Sàn** (Platform Voucher) và **Voucher của Cửa Hàng** (Shop Voucher) trong cùng một đơn hàng.
- **FR-31**: Chiến dịch **Flash Sale giờ vàng**: Có đồng hồ đếm ngược thời gian thực, giá ưu đãi đặc biệt và giới hạn số lượng bán.
- **FR-32**: Hệ thống xử lý tải cao Flash Sale qua tầng đệm In-Memory Redis, từ chối yêu cầu vượt quota trong vòng < 2ms.

### 2.5 Ví Điện Tử Sàn & Hoàn Tiền Tức Thì
- **FR-40**: Mỗi doanh nghiệp sở hữu một Ví số dư OfficeHub (`Customer_Wallets`).
- **FR-41**: Khách hàng có thể dùng số dư ví để thanh toán đơn hàng.
- **FR-42**: Khi có sự cố hủy đơn hoặc khiếu nại được duyệt, tiền được **hoàn trả tức thì vào Ví sàn** để khách tái sử dụng ngay.
- **FR-43**: Tích lũy điểm thưởng thành viên (Loyalty Points) sau mỗi đơn hàng giao thành công để thăng hạng thành viên.

### 2.6 Đấu Thầu Ngược B2B (Reverse Auction / E-Procurement)
- **FR-50**: Doanh nghiệp mở gói thầu mua số lượng lớn (kèm số lượng, ngân sách trần, hạn đóng thầu).
- **FR-51**: Các shop trên sàn vào nộp hồ sơ chào giá cạnh tranh kèm cam kết bảo hành và thời gian giao hàng.
- **FR-52**: Doanh nghiệp bấm trao thầu (Award) $\rightarrow$ Hệ thống tự động tạo đơn hàng khóa giá ưu đãi thầu.

### 2.7 In-App Chat Thời Gian Thực Khách - Cửa Hàng
- **FR-55**: Khách hàng có thể bấm nút "Chat với Shop" để trao đổi trực tiếp với nhân viên shop.
- **FR-56**: Hỗ trợ gửi tin nhắn văn bản, hỏi tồn kho và gửi link sản phẩm cần tư vấn.

### 2.8 Giao Vận Thông Minh & Bằng Chứng Ảnh POD
- **FR-60**: Tách lô giao riêng biệt theo từng shop (`PACKING` $\rightarrow$ `IN_TRANSIT` $\rightarrow$ `DELIVERED`).
- **FR-61**: Shipper tải ảnh chụp bằng chứng giao hàng có chữ ký người nhận (Proof of Delivery - POD) lên hệ thống.
- **FR-62**: Khi lô hàng chuyển sang `DELIVERED`, tự động phát hành Hóa đơn GTGT điện tử riêng của shop đó.
- **FR-63**: Tự động tính hoa hồng sàn (5%–6%), ghi nhận tiền thực nhận vào `Shop_Settlements` ở trạng thái `READY`.
- **FR-64**: Admin sàn kiểm tra đối soát và bấm giải ngân/quyết toán tiền cho shop.

### 2.9 Hậu Mãi, Đánh Giá & Xử Lý Khiếu Nại
- **FR-65**: Khách hàng chấm điểm 1–5 sao và viết nhận xét đánh giá chất lượng sản phẩm.
- **FR-66**: Khách hàng tạo **Ticket khiếu nại** nếu hàng bị lỗi, vỡ hỏng hoặc thiếu số lượng.
- **FR-67**: Cửa hàng nhận thông báo khiếu nại để giải trình; Admin đóng vai trò trọng tài (Maker-Checker) ra quyết định bồi thường hoàn tiền vào ví.

### 2.10 AI Semantic Search & Procurement Copilot
- **FR-70**: Tìm kiếm thông minh theo ngôn ngữ tự nhiên (AI Semantic Search).
- **FR-71**: Khối "Thường được mua cùng nhau" (Cross-shop bundles): Gợi ý combo Máy in Minh Long + Mực in + Giấy in An Phát.
- **FR-72**: Tối ưu giỏ hàng thông minh (Smart Cart): Nhắc khách mua thêm số lượng để đạt mốc chiết khấu bậc thang.
- **FR-73**: **Trợ lý mua sắm AI Copilot**: Khách nhập câu hỏi và ngân sách $\rightarrow$ AI tự tính toán combo tối ưu từ 3 shop và cho phép nạp ngay vào giỏ hàng.

### 2.11 Nghiệp Vụ Điện Toán Đám Mây & An Ninh
- **FR-80**: Step Functions Saga điều phối chuỗi T0 $\rightarrow$ T5 và tự động bù trừ C3 $\rightarrow$ C1 khi xảy ra lỗi.
- **FR-81**: Kiến trúc Event-Driven qua Amazon EventBridge phát sự kiện tách rời các service.
- **FR-82**: AWS WAF chặn đứng các đợt tấn công DDoS và giới hạn Rate Limiting chống spam bot.
- **FR-83**: DynamoDB Streams stream toàn bộ biến động sang S3 Data Lake để phục vụ phân tích báo cáo bằng Amazon Athena SQL.
- **FR-84**: Bảng công tắc tiêm lỗi (Chaos Engineering) phục vụ demo trực tiếp quá trình tự phục hồi của đám mây.

---

## 3. Danh Sách 15 Màn Hình Giao Diện Người Dùng (UI Layouts)

Hệ thống cung cấp thanh điều hướng chuyển đổi vai trò (Role Switcher) cho phép trải nghiệm 15 màn hình chuyên biệt:

### Nhóm 1: Dành Cho Khách Hàng (Buyer Mall)
1. **Trang Chủ Sàn & Banner Flash Sale**: Thanh tìm kiếm AI, bộ đếm ngược Flash Sale, danh mục ngành hàng, khối "Gợi ý dành riêng cho bạn".
2. **Gian Hàng Cửa Hàng (Storefront)**: Trang riêng của từng shop (An Phát, Minh Long, Hoàng Gia) hiển thị chứng nhận shop uy tín, đánh giá sao, danh sách sản phẩm và các voucher riêng của shop.
3. **Chi Tiết Sản Phẩm & Trợ Lý Copilot**: Thông số sản phẩm, quy tắc MOQ, bảng giá bậc thang, khối "Thường mua cùng nhau (Cross-shop combo)" và khung chat Trợ lý AI Copilot.
4. **Giỏ Hàng Đa Shop & Khuyến Mãi**: Gom nhóm sản phẩm theo 3 shop, thanh tiến trình gợi ý mua thêm để chạm bậc chiết khấu, bộ chọn Voucher sàn và Voucher shop.
5. **Thanh Toán & Cổng VietQR**: Chọn địa chỉ giao hàng, phương thức VietQR / Net-30 / Ví sàn, bảng quét mã VietQR động với nút copy STK/số tiền/memo và nút xác nhận đã chuyển.
6. **Hộp Thư Phê Duyệt PR**: Dành cho `APPROVER` duyệt các đơn hàng nội bộ vượt hạn mức.
7. **Theo Dõi Đơn Hàng & Vận Đơn**: Xem trạng thái tổng thể, tiến độ vận chuyển chi tiết của từng shop và ảnh ký nhận POD.
8. **Ví Điện Tử Sàn & Điểm Thưởng**: Xem số dư ví OfficeHub, lịch sử hoàn tiền tức thì, điểm tích lũy và hạng thành viên.
9. **Sàn Đấu Thầu Ngược B2B**: Mở gói thầu mới, xem danh sách các shop đã nộp giá chào và bấm nút trao thầu.
10. **Khung Chat Khách - Shop**: Cửa sổ chat nhắn tin thời gian thực với nhân viên tư vấn của cửa hàng.
11. **Hậu Mãi, Đánh Giá & Khiếu Nại**: Tải hóa đơn GTGT điện tử, chấm điểm 1–5 sao sản phẩm, form gửi ticket khiếu nại kèm ảnh đính kèm.

### Nhóm 2: Dành Cho Cửa Hàng (Seller Center — 3 Shop)
12. **Cổng Cửa Hàng — Quản Lý Đơn Hàng & Chuông Báo**: **Chuông reo 🔔 và popup khi có đơn mới**, duyệt đóng gói, bàn giao vận đơn, tải ảnh bằng chứng giao hàng POD.
13. **Cổng Cửa Hàng — Kho Hàng, Voucher & Báo Giá Thầu**: Cập nhật số lượng tồn kho (Optimistic Lock), tạo mã giảm giá shop, xem danh sách gói thầu B2B mở và nộp giá chào thầu.

### Nhóm 3: Dành Cho Quản Trị Sàn (Platform Admin Center)
14. **Quản Trị Sàn — Quản Lý Shop, KYB, Đối Soát & Khiếu Nại**: Duyệt shop, duyệt hồ sơ KYB doanh nghiệp, xem bảng đối soát hoa hồng sàn 5%, bấm nút giải ngân chi trả cho shop, đóng vai trò trọng tài phân xử ticket khiếu nại (bấm duyệt hoàn tiền vào ví khách).
15. **Quản Trị Sàn — Saga Inspector, Bảng Tiêm Lỗi & Athena SQL**: Sơ đồ Step Functions thời gian thực, truy vết execution logs, bảng công tắc tiêm lỗi (Chaos Engineering) và khung chạy câu lệnh SQL phân tích dữ liệu trên S3 Data Lake.
