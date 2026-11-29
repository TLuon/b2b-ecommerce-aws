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

Toàn bộ tài liệu chi tiết được tổ chức trong thư mục [v.docs/plan/](v.docs/plan/):

| # | Tài liệu | Nội dung và điểm nhấn |
|---|---|---|
| **01** | [01-architecture.md](v.docs/plan/01-architecture.md) | Kiến trúc tổng thể hệ thống, sơ đồ AWS Serverless mở rộng (WAF, EventBridge, Redis, Data Lake, Athena), 5 sơ đồ Sequence chi tiết, 10 quyết định kiến trúc ADR. |
| **02** | [02-erd.md](v.docs/plan/02-erd.md) | Sơ đồ ERD logic toàn diện, từ điển chi tiết **23 bảng DynamoDB**, cấu trúc khóa PK/SK, GSI, cơ chế TTL và công thức tài chính đối soát hoa hồng. |
| **03** | [03-spec.md](v.docs/plan/03-spec.md) | Đặc tả 80 yêu cầu chức năng (FR), ma trận phân quyền RBAC, quy tắc tính giá 4 bậc, voucher đa tầng, đấu thầu B2B, quy trình hậu mãi và **15 màn hình giao diện người dùng**. |
| **04** | [04-api-spec.md](v.docs/plan/04-api-spec.md) | Đặc tả toàn bộ REST API: Checkout Saga, VietQR, Chuông báo Realtime, Chat, Đấu thầu B2B, Vouchers, Ví điện tử, Hậu mãi, AI Copilot và truy vấn Athena Data Lake. |
| **05** | [05-saga-asl.md](v.docs/plan/05-saga-asl.md) | Ngôn ngữ máy trạng thái ASL của AWS Step Functions, chính sách Retry có Full Jitter, Catch giữ ngữ cảnh, xử lý hoàn tiền ví và phục hồi SQS DLQ. |
| **06** | [06-setup.md](v.docs/plan/06-setup.md) | Hướng dẫn cài đặt trọn gói: Chạy Local Runner thử nghiệm tức thì trên máy tính & Quy trình triển khai Cloud tự động bằng AWS SAM Infrastructure as Code (IaC). |
| **07** | [07-seed-data.md](v.docs/plan/07-seed-data.md) | Toàn bộ dữ liệu mẫu khởi tạo: 3 shop, 10 SKU, gói combo AI, chiến dịch Flash Sale, Vouchers sàn & shop, phiên đấu thầu B2B, số dư ví và tài khoản theo vai trò. |
| **08** | [08-test-plan.md](v.docs/plan/08-test-plan.md) | Kịch bản kiểm thử: 5 kịch bản thực nghiệm Saga/Cloud, tải đột biến Flash Sale (k6 100 VUs), kiểm thử VietQR, chuông báo, và **Kịch bản thuyết trình bảo vệ đồ án trước Hội đồng**. |
| **09** | [09-task-assignment-person-a.md](v.docs/plan/09-task-assignment-person-a.md) | **Phân công nhiệm vụ chi tiết Người A**: Kỹ sư trưởng Giao dịch sàn & Điều phối đám mây (Saga Step Functions, VietQR, Khóa âm kho, Chuông báo realtime, 12 bảng DynamoDB, 7 màn hình UI). |
| **10** | [10-task-assignment-person-b.md](v.docs/plan/10-task-assignment-person-b.md) | **Phân công nhiệm vụ chi tiết Người B**: Kỹ sư trưởng Hệ sinh thái mở rộng, An ninh & Dữ liệu lớn (Voucher đa tầng, Flash Sale, Đấu thầu B2B, Ví sàn, Chat, EventBridge, Redis, S3 Data Lake, Athena SQL, WAF, 11 bảng DynamoDB, 8 màn hình UI). |

---

## 4. Kịch Bản & Chiến Lược Trình Bày Khi Bảo Vệ Đồ Án

Để đạt điểm tối đa từ cả hai hội đồng giảng viên (Thương mại điện tử & Điện toán đám mây), hãy trình bày theo 4 phần mạch lạc sau:

```mermaid
flowchart LR
    P1["1. Đặt vấn đề &<br/>Mô hình Sàn đa shop"] --> P2["2. Demo Live TMĐT:<br/>VietQR, Realtime, AI, Voucher"]
    P2 --> P3["3. Mổ xẻ Kiến trúc Cloud:<br/>Saga, Chống âm kho, Idempotency"]
    P3 --> P4["4. Tiêm lỗi trực tiếp &<br/>Minh chứng CloudWatch"]
```

Chi tiết kịch bản từng câu thoại và bảng câu hỏi phản biện xem tại [v.docs/plan/08-test-plan.md](v.docs/plan/08-test-plan.md#4-kịch-bản-thuyết-trình--trả-lời-phản-biện-trước-hội-đồng).
