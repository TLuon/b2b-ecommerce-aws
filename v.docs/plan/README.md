# OfficeHub B2B Enterprise — Nền Tảng TMĐT Đa Cửa Hàng & Kiến Trúc Đám Mây AWS Chịu Lỗi Cao

> **Đồ án liên môn:** Tích hợp chuyên sâu giữa **Thương mại điện tử** và **Điện toán đám mây**.  
> **Tên hệ thống:** OfficeHub B2B Enterprise Marketplace & Cloud Orchestration.  
> **Mục tiêu:** Xây dựng sàn thương mại điện tử đa nhà cung cấp đẳng cấp doanh nghiệp trên nền tảng AWS Serverless, tích hợp AI gợi ý, thanh toán VietQR động, và cơ chế giao dịch phân tán Saga đảm bảo tính toàn vẹn 100%.

---

## 1. Ma Trận Đột Phá Giữa Hai Môn Học

Hệ thống được thiết kế theo tỷ lệ **50% Thương mại điện tử thực chiến** và **50% Kỹ thuật Điện toán đám mây đỉnh cao**:

```
                                  ┌──────────────────────────────────────────────┐
                                  │           OFFICEHUB B2B ENTERPRISE           │
                                  └──────────────────────────────────────────────┘
                                                  /              \
                                                 /                \
        ┌──────────────────────────────────────────────┐    ┌──────────────────────────────────────────────┐
        │        THƯƠNG MẠI ĐIỆN TỬ THỰC CHIẾN         │    │         ĐIỆN TOÁN ĐÁM MÂY CHỊU LỖI           │
        ├──────────────────────────────────────────────┤    ├──────────────────────────────────────────────┤
        │ 1. Mô hình Sàn Đa Shop (3 Shop chủ lực)      │    │ 1. Kiến trúc Thuần Serverless (FaaS + DBaaS) │
        │ 2. Giỏ hàng đa shop & Thanh toán VietQR động │    │ 2. Saga Orchestration (AWS Step Functions)   │
        │ 3. Khuyến mãi: Voucher đa tầng & Flash Sale  │    │ 3. Chống bán âm kho (Optimistic Locking)    │
        │ 4. Ví điện tử sàn & Hoàn tiền tức thì        │    │ 4. Tính lũy thừa (Idempotency Key & TTL)     │
        │ 5. Đấu thầu ngược B2B (Reverse Auction)      │    │ 5. Event-Driven Architecture (EventBridge)   │
        │ 6. In-App Chat thời gian thực Khách - Shop   │    │ 6. Bộ nhớ đệm phân tán (ElastiCache Redis)   │
        │ 7. Giao vận thông minh & Bằng chứng ảnh POD  │    │ 7. S3 Data Lake + Serverless Athena SQL      │
        │ 8. Hóa đơn GTGT riêng từng shop & Đối soát   │    │ 8. An ninh WAF chống DDoS & Mã hóa KMS       │
        │ 9. Hậu mãi: Đánh giá 5 sao & Khiếu nại       │    │ 9. Tự phục hồi: SQS Dead-Letter Queue + SNS  │
        │ 10. AI Semantic Search & Procurement Copilot │    │ 10. CloudWatch Dashboard, Logs & Tiêm lỗi    │
        └──────────────────────────────────────────────┘    └──────────────────────────────────────────────┘
```

---

## 2. Hệ Thống 3 Cổng Truy Cập Độc Lập (3 Role Portals)

Hệ thống cung cấp thanh chuyển đổi vai trò (Role Switcher) nhanh chóng, cho phép người dùng hoặc giám khảo kiểm thử trải nghiệm ngay lập tức cả 3 góc nhìn:

1. **Khách hàng (Buyer Mall)**: Dành cho doanh nghiệp mua sắm. Trải nghiệm mua sắm mượt mà như Shopee, tìm kiếm bằng AI, nhận gợi ý combo liên shop, săn voucher, quét VietQR, theo dõi kiện hàng, chat với shop và gửi khiếu nại.
2. **Cửa hàng (Seller Center — 3 Shop)**: Dành cho 3 nhà bán hàng chuyên biệt:
   - `SHOP-ANPHAT`: Văn phòng phẩm, giấy in, bút viết, hồ sơ.
   - `SHOP-MINHLONG`: Thiết bị máy in, mực in chính hãng.
   - `SHOP-HOANGGIA`: Bàn ghế công thái học, trang thiết bị bảo hộ lao động.
   - **Tính năng độc quyền**: Chuông reo Realtime 🔔 khi có đơn mới, quản lý đóng gói/vận chuyển, tạo voucher shop, tham gia nộp giá đấu thầu ngược, đối soát doanh thu sau khi trừ 5% hoa hồng sàn.
3. **Quản trị Sàn (Platform Admin Center)**: Quyền lực tối cao điều hành sàn: Duyệt shop, duyệt hồ sơ pháp lý KYB, cấu hình hoa hồng sàn, giải ngân đối soát cho shop, phân xử khiếu nại (trọng tài Maker-Checker), giám sát sơ đồ Saga Step Functions và bảng công tắc tiêm lỗi (Chaos Engineering).

---

## 3. Mục Lục Bộ Tài Liệu Kỹ Thuật Chi Tiết

| # | Tài liệu | Nội dung và điểm nhấn |
|---|---|---|
| **01** | [01-architecture.md](01-architecture.md) | Kiến trúc tổng thể hệ thống, sơ đồ AWS Serverless mở rộng (WAF, EventBridge, Redis, Data Lake, Athena), 5 sơ đồ Sequence chi tiết, 10 quyết định kiến trúc ADR. |
| **02** | [02-erd.md](02-erd.md) | Sơ đồ ERD logic toàn diện, từ điển chi tiết **23 bảng DynamoDB**, cấu trúc khóa PK/SK, GSI, cơ chế TTL và công thức tài chính đối soát hoa hồng. |
| **03** | [03-spec.md](03-spec.md) | Đặc tả 80 yêu cầu chức năng (FR), ma trận phân quyền RBAC, quy tắc tính giá 4 bậc, voucher đa tầng, đấu thầu B2B, quy trình hậu mãi và **15 màn hình giao diện người dùng**. |
| **04** | [04-api-spec.md](04-api-spec.md) | Đặc tả toàn bộ REST API: Checkout Saga, VietQR, Chuông báo Realtime, Chat, Đấu thầu B2B, Vouchers, Ví điện tử, Hậu mãi, AI Copilot và truy vấn Athena Data Lake. |
| **05** | [05-saga-asl.md](05-saga-asl.md) | Ngôn ngữ máy trạng thái ASL của AWS Step Functions, chính sách Retry có Full Jitter, Catch giữ ngữ cảnh, xử lý hoàn tiền ví và phục hồi SQS DLQ. |
| **06** | [06-setup.md](06-setup.md) | Hướng dẫn cài đặt trọn gói: Chạy Local Runner thử nghiệm tức thì trên máy tính & Quy trình triển khai Cloud tự động bằng AWS SAM Infrastructure as Code (IaC). |
| **07** | [07-seed-data.md](07-seed-data.md) | Toàn bộ dữ liệu mẫu khởi tạo: 3 shop, 10 SKU, gói combo AI, chiến dịch Flash Sale, Vouchers sàn & shop, phiên đấu thầu B2B, số dư ví và tài khoản theo vai trò. |
| **08** | [08-test-plan.md](08-test-plan.md) | Kịch bản kiểm thử: 5 kịch bản thực nghiệm Saga/Cloud, tải đột biến Flash Sale (k6 100 VUs), kiểm thử VietQR, chuông báo, và **Kịch bản thuyết trình bảo vệ đồ án trước Hội đồng**. |
| **09** | [09-task-assignment-person-a.md](09-task-assignment-person-a.md) | **Phân công nhiệm vụ chi tiết Người A**: Kỹ sư trưởng Giao dịch sàn & Điều phối đám mây (Saga Step Functions, VietQR, Khóa âm kho, Chuông báo realtime, 12 bảng DynamoDB, 7 màn hình UI). |
| **10** | [10-task-assignment-person-b.md](10-task-assignment-person-b.md) | **Phân công nhiệm vụ chi tiết Người B**: Kỹ sư trưởng Hệ sinh thái mở rộng, An ninh & Dữ liệu lớn (Voucher đa tầng, Flash Sale, Đấu thầu B2B, Ví sàn, Chat, EventBridge, Redis, S3 Data Lake, Athena SQL, WAF, 11 bảng DynamoDB, 8 màn hình UI). |

---

## 4. Kịch Bản & Chiến Lược Trình Bày Khi Bảo Vệ Đồ Án

Để đạt điểm tối đa từ cả hai hội đồng giảng viên (Thương mại điện tử & Điện toán đám mây), hãy trình bày theo 4 phần mạch lạc sau:

```mermaid
flowchart LR
    P1["1. Đặt vấn đề &<br/>Mô hình Sàn đa shop"] --> P2["2. Demo Live TMĐT:<br/>VietQR, Realtime, AI, Voucher"]
    P2 --> P3["3. Mổ xẻ Kiến trúc Cloud:<br/>Saga, Chống âm kho, Idempotency"]
    P3 --> P4["4. Tiêm lỗi trực tiếp &<br/>Minh chứng CloudWatch"]
```

1. **Phần 1: Khai mở bài toán thực tế (3 phút)**:
   - Nêu bài toán nhức nhối của TMĐT B2B: Mua hàng từ nhiều nhà cung cấp khác nhau nhưng muốn thanh toán 1 lần, xuất hóa đơn VAT riêng từng shop, và kiểm soát công nợ chặt chẽ.
   - Giới thiệu 3 shop mẫu trên sàn đại diện cho 3 ngành hàng văn phòng phẩm, in ấn và nội thất.
2. **Phần 2: Demo trực tiếp trải nghiệm người dùng (7 phút)**:
   - Dùng tài khoản Khách hàng: Tìm kiếm bằng AI Copilot $\rightarrow$ Nhập *"Ngân sách 20 triệu cho 15 nhân viên"* $\rightarrow$ AI lên combo $\rightarrow$ Gom hàng của cả 3 Shop vào giỏ $\rightarrow$ Áp dụng Voucher $\rightarrow$ Bấm Checkout $\rightarrow$ Hiển thị mã **VietQR động chuẩn ngân hàng**.
   - Mở đồng thời màn hình Cửa hàng: **Chuông báo reo 🔔**, popup đơn mới hiện lên tức thì.
   - Chuyển sang Cửa hàng bấm đóng gói, giao hàng $\rightarrow$ Hệ thống tự động xuất **Hóa đơn GTGT điện tử riêng của shop** và đối soát hoa hồng sàn 5%.
   - Demo Hậu mãi: Đánh giá 5 sao và tạo Ticket khiếu nại $\rightarrow$ Admin vào phân xử hoàn tiền tức thì vào Ví sàn.
3. **Phần 3: Trình diễn kỹ thuật Điện toán đám mây (7 phút)**:
   - Mở màn hình **Saga Inspector**: Cho hội đồng xem đồ thị xanh lá cây của Step Functions đang điều phối xuyên suốt các hàm Lambda T0 $\rightarrow$ T5.
   - Giải thích cơ chế **Optimistic Locking** (`version` + `ConditionExpression`): Chứng minh tại sao khi 20 request đồng thời tranh chấp 5 tồn kho thì không bao giờ bị âm kho.
   - Giải thích cơ chế **Idempotency**: Gửi lại request 3 lần mà không bị trừ tiền hoặc trừ kho lần 2.
4. **Phần 4: Tiêm lỗi (Chaos Engineering) & Kết luận (3 phút)**:
   - Bật công tắc `FAULT_INJECT=PAYMENT_FAIL` hoặc `SHIPPING_FAIL` ngay trên giao diện Quản trị sàn.
   - Bấm đặt hàng lại $\rightarrow$ Chỉ cho giảng viên thấy Step Functions chuyển sang màu cam/đỏ, tự động kích hoạt chuỗi bù trừ C3 $\rightarrow$ C2 $\rightarrow$ C1, nhả kho về nguyên vẹn và mở khóa tiền an toàn.
   - Mở CloudWatch Dashboard chứng minh các chỉ số đo lường thực tế.
