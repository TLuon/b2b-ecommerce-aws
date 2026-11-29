# 10 — Bản Phân Công Nhiệm Vụ & Hướng Dẫn Thực Hiện: NGƯỜI B
## (Advanced E-Commerce & Big Data/AI Cloud Lead)

---

## 1. Thông Tin Chung & Định Vị Vai Trò

- **Họ tên thành viên:** [Điền tên Người B]
- **Chức danh đảm nhiệm:** Kỹ Sư Trưởng Hệ Sinh Thái Mở Rộng, An Ninh & Dữ Liệu Lớn Đám Mây (*Advanced E-Commerce & Big Data/AI Cloud Lead*).
- **Tỷ trọng đóng góp:** **50% khối lượng toàn bộ đồ án**.
- **Mục tiêu cốt lõi:**
  - *Về Thương mại điện tử:* Xây dựng các tính năng nâng cao chuẩn sàn Shopee/Amazon: Voucher đa tầng (Sàn + Shop), Flash Sale giờ vàng đếm ngược, Ví điện tử hoàn tiền tức thì, Đấu thầu ngược B2B (Reverse Auction), In-App Chat trực tiếp, Hậu mãi phân xử khiếu nại (Maker-Checker), Bằng chứng giao hàng số (POD) và Trợ lý AI Procurement Copilot.
  - *Về Điện toán đám mây:* Làm chủ hạ tầng hướng sự kiện **Amazon EventBridge**, bộ nhớ đệm phân tán **Amazon ElastiCache Redis**, hồ dữ liệu **Serverless Data Lake (DynamoDB Streams $\rightarrow$ S3 $\rightarrow$ Athena SQL)**, an ninh đám mây với **AWS WAF & AWS KMS**, và Bảng điều khiển Quản trị Sàn tích hợp **Công tắc tiêm lỗi (Chaos Engineering)**.

---

## 2. Bức Tranh Toàn Cảnh Dự Án & Vị Trí Của Người B

Trong hệ sinh thái OfficeHub B2B:
- **Người A** làm chủ **Trục xương sống giao dịch (Transaction Spine)**: Giỏ hàng đa shop, Step Functions Saga, thanh toán VietQR, khóa kho chống âm kho, chuông báo cửa hàng, tách lô và xuất hóa đơn VAT.
- **Người B** làm chủ **Hệ sinh thái thông minh, An ninh & Dữ liệu lớn (Ecosystem, Security & Data Lake)**: Mở rộng các nghiệp vụ thương mại cao cấp (Vouchers, Flash Sale, Đấu thầu B2B, Ví sàn, Chat, Hậu mãi, AI Copilot) và triển khai các công nghệ Cloud tiên tiến nhất của AWS (EventBridge, Redis Cache, S3 Data Lake, Athena SQL, WAF chống DDoS, CloudWatch Dashboard và Tiêm lỗi Chaos Engineering).

```
       ┌────────────────────────────────────────────────────────┐
       │             NGƯỜI B: HỆ SINH THÁI, DỮ LIỆU & AN NINH   │
       ├────────────────────────────────────────────────────────┤
       │ • Voucher đa tầng (Sàn + Shop) & Flash Sale giờ vàng   │
       │ • Ví điện tử sàn (Customer Wallet) & Hoàn tiền tức thì │
       │ • Đấu thầu ngược B2B (Reverse Auction / E-Procurement) │
       │ • In-App Chat trực tiếp Khách hàng - Cửa hàng          │
       │ • Bằng chứng giao hàng số (Proof of Delivery - POD)   │
       │ • Hậu mãi: Đánh giá 5 sao & Phân xử khiếu nại trọng tài│
       │ • AI Semantic Search & Procurement Copilot theo budget │
       │ • Kiến trúc Hướng sự kiện (Amazon EventBridge)         │
       │ • Bộ nhớ đệm phân tán (Amazon ElastiCache Redis)       │
       │ • Serverless Data Lake (S3 + Amazon Athena SQL)        │
       │ • An ninh AWS WAF chống DDoS, Rate Limit & AWS KMS     │
       │ • Bảng Quản Trị Sàn, Saga Inspector & Công Tắc Tiêm Lỗi│
       └────────────────────────────────────────────────────────┘
```

---

## 3. Danh Mục Trách Nhiệm Chi Tiết (Deliverables) Của Người B

### 3.1 Các Bảng Cơ Sở Dữ Liệu DynamoDB Sở Hữu (11 Bảng)
Người B thiết kế, tạo bảng, định nghĩa PK/SK/GSI và quản lý dữ liệu cho 11 bảng sau:
1. `Platform_Vouchers`: Quản lý voucher do sàn tài trợ (`OFFICEHUB10`, `FREESHIP50`), loại giảm %, hạn mức giảm trần, số lượt dùng tối đa.
2. `Shop_Vouchers`: Quản lý voucher do từng shop tự phát hành (`ANPHAT50K`, `MINHLONG100K`).
3. `Customer_Wallets`: Ví số dư OfficeHub của doanh nghiệp, số dư khả dụng, điểm tích lũy thành viên (`reward_points`), hạng thành viên (`SILVER`, `GOLD`, `PLATINUM`).
4. `B2B_Tenders`: Quản lý các gói đấu thầu mua sắm B2B lớn, ngân sách trần, hạn nộp thầu và hồ sơ chào giá cạnh tranh của các shop (`sk = BID#{shopId}`).
5. `Chat_Messages`: Quản lý tin nhắn trao đổi thời gian thực giữa Khách hàng và 3 Cửa hàng (`pk = CONV#{comp}#{shop}`).
6. `Support_Tickets`: Quản lý đánh giá 1–5 sao và ticket khiếu nại hàng vỡ/thiếu/hỏng, ghi chú phân xử bồi thường của Admin.
7. `Customer_Behavior_Events`: Dữ liệu tracking hành vi clickstream (`VIEW`, `SEARCH`, `ADD_CART`, `ABANDON`) phục vụ AI gợi ý và CDP, bật TTL tự hủy sau 90 ngày.
8. `Idempotency_Records`: Quản lý các key chống trùng lặp request (bật TTL tự hủy trên trường `expiration`).
9. `Flash_Sale_Campaigns`: Cấu hình khung giờ vàng, số lượng bán ưu đãi, thời gian đếm ngược.
10. `Wallet_Transactions`: Lịch sử biến động số dư ví (hoàn tiền khiếu nại, thanh toán đơn hàng).
11. `Tender_Bids`: Chi tiết hồ sơ năng lực và giá chào của từng shop nộp thầu.

---

### 3.2 Các Dịch Vụ Điện Toán Đám Mây Nâng Cao Làm Chủ (AWS Cloud Advanced)
Người B phụ trách cấu hình, kết nối và chứng minh trước Hội đồng các công nghệ Cloud sau:
1. **Amazon EventBridge (Event-Driven Architecture)**:
   - Thiết lập Custom Event Bus `officehub-events`.
   - Tạo Event Rules lắng nghe sự kiện `officehub.order.confirmed` từ Người A để tự động:
     + Kích hoạt Lambda cập nhật điểm thưởng vào Ví sàn.
     + Kích hoạt Lambda ghi nhận sự kiện vào Customer 360 / CDP.
     + Bắn Amazon SNS gửi email xác nhận đơn hàng cho khách.
2. **Amazon ElastiCache Redis (Distributed Caching & High-Throughput)**:
   - Tầng cache In-Memory cho catalog sản phẩm và bảng giá bậc thang.
   - Quản lý quota số lượng Flash Sale giờ vàng trong Redis: Khi 100 khách cùng bấm mua, Redis trừ số lượng cực nhanh (< 2ms) và từ chối ngay khi hết quota, bảo vệ DynamoDB không bị quá tải.
3. **Serverless Data Lake & Big Data Analytics (S3 + Athena SQL)**:
   - Cấu hình DynamoDB Streams (Change Data Capture) $\rightarrow$ Kinesis Data Firehose $\rightarrow$ Lưu dữ liệu Parquet nén trên Amazon S3 Data Lake.
   - Viết các câu lệnh SQL trên **Amazon Athena** để Quản trị sàn có thể chạy báo cáo doanh thu, sản phẩm bán chạy, tỷ lệ hoa hồng mà không cần tốn tài nguyên database chính.
4. **An Ninh & Bảo Mật (AWS WAF & AWS KMS)**:
   - Cấu hình AWS WAF gắn trước CloudFront: Bật Rule chống tấn công DDoS, chặn SQL Injection, XSS, và luật **Rate Limiting** (chặn IP gửi quá 100 request/phút để chống bot cào dữ liệu).
   - Thiết lập AWS KMS mã hóa toàn bộ dữ liệu tài chính tĩnh và AWS Secrets Manager lưu trữ secret key webhook.
5. **Giám Sát Vận Hành & Khôi Phục Thảm Họa (Observability & Disaster Recovery)**:
   - Tạo CloudWatch Dashboard `OfficeHub-Operations` hiển thị metric thời gian thực.
   - Cấu hình DynamoDB Point-in-Time Recovery (PITR) cho phép khôi phục dữ liệu về bất kỳ giây nào trong 35 ngày.
   - Xây dựng **Bảng Công Tắc Tiêm Lỗi (Chaos Engineering Panel)** trên giao diện Admin để Người A và B cùng demo khả năng tự phục hồi của Saga.

---

### 3.3 Các REST API Handlers Phụ Trách (Backend Lambda)
Người B viết mã nguồn cho các endpoint trong thư mục `src/api/` phục vụ các tính năng mở rộng:
1. `GET /vouchers`: Lấy danh sách voucher sàn và voucher shop khả dụng.
2. `POST /shops/{shopId}/vouchers`: Cửa hàng tạo mã giảm giá riêng của shop.
3. `GET /flash-sales/active`: Lấy danh sách sản phẩm Flash Sale đang diễn ra kèm thời gian đếm ngược.
4. `GET /wallet/balance`: Xem số dư ví sàn, điểm thưởng và hạng thành viên.
5. `POST /wallet/pay`: Trừ tiền ví để thanh toán đơn hàng (sử dụng Optimistic Locking).
6. `POST /tenders`: Doanh nghiệp mở gói thầu B2B số lượng lớn.
7. `GET /tenders` & `GET /tenders/{id}`: Xem chi tiết gói thầu và các hồ sơ chào giá.
8. `POST /tenders/{id}/bid`: Cửa hàng nộp hồ sơ chào giá thầu cạnh tranh.
9. `POST /tenders/{id}/award`: Doanh nghiệp chốt trao thầu cho shop chiến thắng.
10. `GET /chat/conversations` & `POST /chat/messages`: API In-App Chat thời gian thực.
11. `POST /orders/{id}/reviews`: Khách hàng chấm điểm 1–5 sao và viết nhận xét sản phẩm.
12. `POST /orders/{id}/support-tickets`: Khách hàng tạo ticket khiếu nại (báo hàng vỡ/thiếu).
13. `GET /support-tickets`: Lấy danh sách ticket theo khách, shop hoặc admin.
14. `PATCH /admin/support-tickets/{id}/resolve`: Admin phân xử bồi thường, tự động cộng tiền vào ví khách.
15. `POST /analytics/events`: Thu thập sự kiện tracking hành vi (`VIEW`, `SEARCH`, `ADD_CART`).
16. `POST /ai/search`: Tìm kiếm thông minh bằng ngôn ngữ tự nhiên.
17. `POST /ai/procurement-copilot`: **Trợ lý AI bóc tách ngân sách và lên combo tối ưu từ 3 shop**.
18. `POST /admin/analytics/athena-query`: Chạy câu lệnh Serverless SQL phân tích dữ liệu trên S3 Data Lake.

---

### 3.4 Các Màn Hình Giao Diện UI Phụ Trách (8 Màn Hình)
Người B chịu trách nhiệm giao diện, luồng UX và kết nối API cho 8 màn hình sau:
1. **Trang Chủ Flash Sale & Gợi Ý AI**: Banner đếm ngược giờ vàng Flash Sale, khối gợi ý combo liên shop "Thường mua cùng nhau".
2. **Khung Chat Trực Tiếp Khách - Shop**: Cửa sổ nhắn tin thời gian thực giữa Khách hàng và nhân viên tư vấn của cửa hàng.
3. **Màn Hình Ví Điện Tử Sàn & Điểm Thưởng**: Hiển thị số dư ví, huy hiệu thành viên (Gold/Silver), lịch sử hoàn tiền tức thì.
4. **Sàn Đấu Thầu Ngược B2B (E-Procurement)**: Giao diện mở thầu, bảng so sánh giá và thời gian bảo hành của các shop nộp thầu, nút trao thầu.
5. **Hậu Mãi, Đánh Giá & Gửi Khiếu Nại**: Form chấm 5 sao, form gửi khiếu nại kèm đính kèm ảnh kiện hàng bị lỗi.
6. **Cổng Cửa Hàng — Quản Lý Voucher & Báo Giá Thầu**: Shop tự tạo mã giảm giá shop, xem danh sách gói thầu mở và nộp giá chào.
7. **Quản Trị Sàn — Quản Lý Toàn Sàn & Trọng Tài Khiếu Nại**: Duyệt mở shop, duyệt KYB, xem bảng tính hoa hồng 5%, nút bấm duyệt bồi thường hoàn tiền vào ví khách.
8. **Quản Trị Sàn — Saga Inspector, Tiêm Lỗi & Athena SQL**: Sơ đồ Step Functions thời gian thực, bảng công tắc tiêm lỗi (Chaos Engineering), khung chạy câu lệnh SQL phân tích dữ liệu trên S3 Data Lake.

---

## 4. Điểm Giao Tiếp & Hợp Đồng Tích Hợp Với Người A (Integration Contracts)

1. **Cung cấp Module Tính Voucher cho Người A**:
   - Người B viết hàm `pricing.apply_vouchers(cart, voucher_codes)`: nhận vào danh sách món hàng trong giỏ, mã voucher sàn, mã voucher shop $\rightarrow$ trả về số tiền được giảm giá và cập nhật lại `final_payable_amount` cho Người A chốt đơn.
2. **Lắng nghe Sự Kiện từ Saga của Người A (EventBridge Subscriber)**:
   - Khi Người A kết thúc bước T5 của Step Functions và phát sự kiện `officehub.order.confirmed`, EventBridge Rule của Người B sẽ tự động kích hoạt Lambda cộng điểm tích lũy vào Ví sàn và stream dữ liệu sang S3 Data Lake.
3. **Cung cấp Module Thanh Toán / Hoàn Tiền Ví cho Saga của Người A**:
   - Nếu khách chọn thanh toán bằng Ví sàn: Người A gọi module trừ tiền ví của Người B tại bước T3.
   - Nếu đơn hàng lỗi phải rollback: Người A gọi module hoàn tiền ví của Người B tại bước C3 để trả lại tiền ngay vào ví khách.
4. **Cung cấp Tầng Caching Redis cho Catalog của Người A**:
   - Người B dựng tầng đệm Redis: hàm `GET /products` của Người A sẽ đọc trước từ Redis Cache của Người B để đạt tốc độ < 2ms trước khi fallback về DynamoDB.

---

## 5. Lộ Trình Triển Khai Chi Tiết Của Người B (Sprint Plan)

- **Giai đoạn 1 (Tuần 1): Cơ sở dữ liệu Mở rộng & Module Khuyến Mãi, Ví Sàn**:
  - Tạo 11 bảng DynamoDB của Người B.
  - Viết module tính toán Voucher đa tầng (Sàn + Shop).
  - Viết API Ví điện tử sàn (`Customer_Wallets`) và xử lý hoàn tiền tức thì.
- **Giai đoạn 2 (Tuần 2): Đấu Thầu B2B, Hậu Mãi & Tích hợp EventBridge**:
  - Viết API Đấu thầu ngược B2B (`B2B_Tenders`, nộp giá chào, trao thầu).
  - Viết API Hậu mãi: Đánh giá 5 sao và Ticket khiếu nại (Admin Maker-Checker).
  - Thiết lập Custom Event Bus trên Amazon EventBridge và tạo các Event Rule lắng nghe sự kiện đơn hàng.
- **Giai đoạn 3 (Tuần 3): AI Copilot, Redis Caching & Serverless Data Lake**:
  - Xây dựng module AI Semantic Search & Procurement Copilot (bóc tách câu hỏi tự nhiên và lên combo tối ưu ngân sách từ 3 shop).
  - Dựng tầng đệm ElastiCache Redis cho catalog và quota Flash Sale giờ vàng.
  - Thiết lập DynamoDB Streams $\rightarrow$ Kinesis Firehose $\rightarrow$ S3 Data Lake $\rightarrow$ Amazon Athena SQL.
- **Giai đoạn 4 (Tuần 4): Frontend 8 Màn Hình, Cấu Hình WAF & Demo Thuyết Trình**:
  - Xây dựng 8 màn hình giao diện của Người B (đặc biệt là Màn hình Quản trị Sàn, Saga Inspector và Bảng Tiêm Lỗi).
  - Cấu hình AWS WAF chống DDoS và Rate Limiting.
  - Chạy kịch bản kiểm thử tải cao Flash Sale với k6 (100 VUs).
  - Cùng Người A tổng duyệt kịch bản bảo vệ đồ án trước Hội đồng.

---

## 6. Kịch Bản Thuyết Trình & Trả Lời Của Người B Khi Bảo Vệ

Khi đứng trước Hội đồng chấm điểm, Người B sẽ đại diện nhóm trình bày các phần sau:

### Lời thoại mở đầu phần kỹ thuật của Người B:
> *"Kính thưa quý thầy cô, em là [Tên Người B]. Em phụ trách mảng Hệ Sinh Thái Mở Rộng, An Ninh và Dữ Liệu Lớn Đám Mây.  
> Sau khi Người A đã hoàn tất trục xương sống giao dịch cốt lõi, phần việc của em là nâng tầm hệ thống lên tiêu chuẩn của các sàn TMĐT hàng đầu như Shopee và Amazon:  
> Thứ nhất, về mặt TMĐT: Em tích hợp hệ sinh thái khuyến mãi đa tầng, ví điện tử hoàn tiền tức thì, sàn đấu thầu ngược B2B và trợ lý AI Copilot lên combo theo ngân sách.  
> Thứ hai, về mặt Điện toán đám mây: Em giải quyết bài toán tải đột biến giờ vàng Flash Sale bằng bộ nhớ đệm In-Memory Redis, kiến trúc hướng sự kiện Event-Driven với Amazon EventBridge, bảo mật an ninh với AWS WAF và xây dựng hồ dữ liệu Serverless Data Lake trên S3 truy vấn bằng Athena SQL..."*

### Thứ tự thao tác Demo của Người B:
1. **Demo Trợ lý AI Procurement Copilot**:
   - Mở màn hình Khách hàng: Gõ *"Ngân sách 20 triệu mua đồ setup cho 15 nhân viên mới"* $\rightarrow$ AI tự động bóc tách combo tối ưu từ cả 3 shop, cho phép 1-click thêm toàn bộ vào giỏ hàng.
2. **Demo Voucher đa tầng**:
   - Áp dụng cùng lúc Voucher sàn `OFFICEHUB10` và Voucher shop `ANPHAT50K` $\rightarrow$ Chỉ cho thầy cô thấy mức giảm giá hiển thị rõ ràng trên hóa đơn.
3. **Demo Đấu thầu ngược B2B**:
   - Mở gói thầu 300 ghế công thái học $\rightarrow$ Đăng nhập Shop Hoàng Gia nộp giá chào 720 triệu $\rightarrow$ Bấm nút Trao thầu (Award).
4. **Demo Hậu mãi & Hoàn tiền tức thì vào Ví sàn**:
   - Tạo Ticket khiếu nại hàng bị trầy xước $\rightarrow$ Đăng nhập Admin duyệt bồi thường 500.000đ $\rightarrow$ Mở Ví sàn của khách chỉ cho thầy cô thấy số dư được cộng ngay lập tức.
5. **Demo Quản trị Sàn, Tiêm lỗi & Athena SQL**:
   - Mở màn hình Quản trị sàn: Chạy câu lệnh SQL trên Amazon Athena phân tích doanh thu 3 shop trực tiếp từ S3 Data Lake.
   - Bật công tắc tiêm lỗi `FAULT_INJECT=PAYMENT_FAIL` để phối hợp với Người A trình diễn quá trình tự phục hồi của Saga.

### Câu hỏi Người B sẽ đứng ra trả lời phản biện:
- *Câu hỏi:* "Làm thế nào hệ thống chịu được lượng truy cập khổng lồ khi có Flash Sale giờ vàng?"
  - *Người B trả lời:* "Dạ thưa thầy cô, em giải quyết bằng 2 tầng phòng vệ đám mây: Tầng 1 là AWS WAF chặn đứng các bot spam tự động bằng luật Rate Limiting. Tầng 2 là bộ nhớ đệm phân tán Amazon ElastiCache Redis lưu trữ quota Flash Sale trên RAM. Khi 100 request cùng ùa vào, Redis kiểm tra và trừ quota trong vòng dưới 2 mili-giây. Các request đến sau khi hết quota bị từ chối ngay tại tầng cache RAM mà không chạm vào DynamoDB, giúp bảo vệ toàn bộ cơ sở dữ liệu không bị sập."
- *Câu hỏi:* "Tại sao dùng EventBridge thay vì gọi trực tiếp giữa các service?"
  - *Người B trả lời:* "Dạ thưa thầy cô, kiến trúc Hướng sự kiện (Event-Driven) giúp hệ thống đạt độ tách rời cao (Loose Coupling). Khi Người A xử lý xong đơn hàng, Người A chỉ cần phát sự kiện `order.confirmed` lên Event Bus mà không cần biết có bao nhiêu service đang nghe. Service của em có thể thêm tính năng mới (như gửi email, cập nhật điểm ví, stream sang Data Lake) mà hoàn toàn không cần can thiệp hay sửa đổi bất kỳ dòng code nào trong luồng đặt hàng chính của Người A."
