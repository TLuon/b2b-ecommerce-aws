# 08 — Kế hoạch kiểm thử & Kịch bản thuyết trình bảo vệ đồ án

Môi trường kiểm thử kích hoạt cờ `DEMO_MODE=true`. Dữ liệu dùng chung nằm ở [07-seed-data.md](07-seed-data.md).

---

## 1. Năm Kịch Bản Thực Nghiệm Điện Toán Đám Mây (Saga & Resilience)

| # | Kịch bản | Thiết lập đầu vào | Kết quả mong đợi | Chỉ số đo lường |
|---|---|---|---|---|
| **1** | **Luồng chuẩn (Happy Path) Đa Shop** | `COMP-001` (Net-30) hoặc `COMP-002` (quét VietQR), giỏ 3 shop (60 thùng A4, 2 hộp mực HP, 3 ghế Ergo) | T1 $\rightarrow$ T5 thành công, trạng thái `CONFIRMED`; `available_qty` giảm đúng; 3 Cửa hàng nhận chuông báo 🔔; 3 lô giao được tạo | `ExecutionTime`, số transition |
| **2** | **Lỗi thanh toán (Pivot Step T3)** | Bật cờ `FAULT_INJECT=PAYMENT_FAIL` hoặc đặt vượt hạn mức `available_credit` | Saga dừng tại T3, kích hoạt bù trừ C2 (nhả kho) $\rightarrow$ C1 (hủy đơn `CANCELLED_COMPENSATED`); kho nguyên vẹn | Tồn kho trước & sau, trạng thái đơn |
| **3** | **Lỗi vận chuyển (T4)** | Bật cờ `FAULT_INJECT=SHIPPING_FAIL` (T3 đã khóa công nợ / trừ tiền) | Chạy đủ chuỗi bù trừ: C3 (mở khóa công nợ/hoàn tiền) $\rightarrow$ C2 (nhả kho) $\rightarrow$ C1 (hủy đơn); không bị treo nợ | `locked_credit` phục hồi nguyên trạng |
| **4** | **Tranh chấp tồn kho đồng thời (Concurrency)** | SKU `TONER-HP78A` tồn kho = 5; Bắn **20 request đồng thời** (mỗi đơn mua 2 hộp, MOQ = 2) | Tối đa 2 đơn thành công (giữ 4 hộp); 18 đơn còn lại bị chặn tại T2 do hết hàng; tồn kho còn đúng 1, **tuyệt đối không âm** | Số đơn thành công vs thất bại, `available_qty` cuối |
| **5** | **Kiểm thử Idempotency (Chống lặp)** | Gửi cùng `Idempotency-Key` 3 lần liên tiếp cho yêu cầu checkout; gửi lặp webhook thanh toán 3 lần | Chỉ duy nhất 1 lần trừ kho và 1 lần thu tiền; 2 lần sau nhận kết quả đã lưu trữ | Số lượng execution Step Functions, số bản ghi DB |

---

## 2. Kịch Bản Kiểm Thử Nghiệp Vụ Thương Mại Điện Tử Nâng Cao

| ID | Nghiệp vụ kiểm thử | Thao tác thực hiện | Kết quả mong đợi |
|---|---|---|---|
| **TC-01** | Vi phạm MOQ | Đặt 3 thùng Giấy A4 (MOQ = 5) | Trả lỗi `422 MOQ_VIOLATION` |
| **TC-02** | Vi phạm Bội số bước nhảy | Đặt 25 cái Bìa còng 7cm (MOQ = 20, bước nhảy = 10) | Trả lỗi `422 MOQ_VIOLATION` (chỉ chấp nhận 20, 30, 40...) |
| **TC-03** | Chặn công ty chưa KYB | Dùng `u-tp-admin` (`COMP-003`, `PENDING_KYB`) bấm đặt hàng | Trả lỗi `403 COMPANY_NOT_VERIFIED` |
| **TC-04** | Ngưỡng duyệt PR nội bộ | `u-sv-req` (`COMP-001`) đặt đơn 30 triệu (> ngưỡng 5 triệu) | Trạng thái `PENDING_INTERNAL_APPROVAL`, **chưa giữ kho**, chưa chạy Saga |
| **TC-05** | Duyệt PR nội bộ | `u-sv-appr` bấm Phê duyệt PR ở TC-04 | Khởi chạy Saga, giữ kho và hoàn tất đặt hàng |
| **TC-06** | Shop bị đình chỉ (`SUSPENDED`) | Thêm sản phẩm của `SHOP-TEST-SUSPENDED` vào giỏ | Bị chặn, trả lỗi `422 SHOP_NOT_ACTIVE` |
| **TC-07** | **Thanh toán VietQR động** | Chọn thanh toán VietQR cho đơn hàng | Hiển thị mã QR chuẩn Vietcombank, STK `9344566957`, memo `DH {orderId}`, nút copy hoạt động |
| **TC-08** | **Chuông báo Realtime cho Shop** | Đặt đơn có hàng của Shop An Phát và Minh Long | Màn hình của Shop An Phát và Minh Long phát chuông reo và hiện popup đơn mới |
| **TC-09** | **Tách lô & Xuất Hóa đơn GTGT** | Shop An Phát bấm giao thành công (`DELIVERED`) | Xuất hóa đơn GTGT riêng của An Phát; Shop Minh Long chưa giao thì chưa có hóa đơn |
| **TC-10** | **Bằng chứng giao hàng (POD)** | Shipper tải ảnh chụp ký nhận kiện hàng lên | URL ảnh S3 hiển thị trên giao diện theo dõi vận đơn |
| **TC-11** | **Đối soát hoa hồng sàn 5%** | Kiểm tra bảng `Shop_Settlements` sau khi giao | Tiền hàng trừ 5% hoa hồng sàn, chuyển sang trạng thái `READY` chờ Admin giải ngân |
| **TC-12** | **Voucher đa tầng (Sàn + Shop)** | Áp dụng mã `OFFICEHUB10` (Sàn) và `ANPHAT50K` (Shop) | Cả 2 voucher được trừ tuần tự và hiển thị chi tiết giảm giá trên hóa đơn |
| **TC-13** | **Đấu thầu ngược B2B** | Doanh nghiệp mở gói thầu 300 ghế, Shop nộp giá chào | Doanh nghiệp bấm trao thầu (Award), tự động sinh đơn hàng khóa giá thầu |
| **TC-14** | **Ví sàn & Hoàn tiền tức thì** | Admin duyệt bồi thường khiếu nại 500.000đ | Ví của công ty được cộng ngay 500.000đ, có thể dùng mua đơn hàng mới |
| **TC-15** | **In-App Chat trực tiếp** | Khách nhắn tin hỏi Shop An Phát về tồn kho | Tin nhắn hiển thị tức thời trên cửa sổ chat của cả Khách và Shop |
| **TC-16** | **AI Semantic Search & Copilot** | Nhập "Setup văn phòng 15 người ngân sách 20 triệu" | AI tự động bóc tách combo tối ưu từ 3 shop, cho phép 1-click thêm toàn bộ vào giỏ |
| **TC-17** | **Tải đột biến Flash Sale** | Dùng k6 bắn 100 request đồng thời vào sản phẩm Flash Sale | Tầng Redis xử lý chặn nhanh < 2ms khi hết quota, không gây sập DB |
| **TC-18** | **Truy vấn Athena SQL Data Lake** | Admin chạy câu lệnh SQL phân tích doanh thu tháng | Trả về bảng tổng hợp doanh thu 3 shop quét trực tiếp từ file Parquet trên S3 |

---

## 3. Checklist Chụp Minh Chứng Nghiệm Thu Khi Báo Cáo

| Minh chứng | Nguồn lấy minh chứng | Ý nghĩa báo cáo trước Hội đồng |
|---|---|---|
| **Sơ đồ Step Functions màu xanh lá** | AWS Console / Local Inspector | Chứng minh chuỗi Saga Happy Path thành công qua 6 bước thuận |
| **Sơ đồ Step Functions nhánh màu cam/đỏ** | AWS Console / Local Inspector | Chứng minh Saga tự động kích hoạt bù trừ C3 $\rightarrow$ C2 $\rightarrow$ C1 khi xảy ra lỗi |
| **Bảng số dư tồn kho trước & sau k6** | DynamoDB Console | Chứng minh tuyệt đối không bao giờ bị âm kho khi 20 request tranh chấp |
| **Giao diện quét VietQR động** | Màn hình Khách hàng | Tích hợp cổng thanh toán chuẩn ngân hàng Việt Nam tự động |
| **Popup chuông reo đơn mới ở Cửa hàng** | Màn hình Cửa hàng | Chứng minh kiến trúc đồng bộ tức thời giữa Khách và 3 Shop |
| **Hóa đơn GTGT điện tử riêng từng shop** | Màn hình Chi tiết đơn hàng | Chứng minh tính pháp lý và cơ chế phân rã hóa đơn sàn marketplace |
| **Bằng chứng ảnh giao hàng POD** | Màn hình Vận đơn | Minh chứng chuyển giao quyền sở hữu hàng hóa thực tế |
| **Bảng đối soát hoa hồng sàn 5%** | Màn hình Admin sàn | Chứng minh mô hình tài chính marketplace thu hộ và trích hoa hồng |
| **Ví số dư & Bồi thường khiếu nại** | Màn hình Ví sàn | Giải quyết bài toán hoàn tiền sau bán hàng (Post-sale) |
| **Kết quả truy vấn Athena Serverless SQL** | Màn hình Admin Analytics | Ứng dụng Big Data & Data Lake trên điện toán đám mây |

---

## 4. Kịch Bản Thuyết Trình & Trả Lời Phản Biện Trước Hội Đồng

Dưới đây là kịch bản mẫu được chuẩn hóa từng bước để bạn tự tin đạt điểm tối đa:

### Bước 1: Mở đầu ấn tượng (2 phút)
> *"Kính thưa quý thầy cô trong Hội đồng,  
> Đồ án của nhóm em mang tên **OfficeHub B2B Enterprise**, giải quyết bài toán giao thoa giữa **Thương mại điện tử đa nhà cung cấp** và **Kiến trúc Điện toán đám mây Serverless chịu lỗi cao**.  
> Trong mô hình này, khách hàng có thể mua hàng của 3 shop khác nhau (Văn phòng phẩm, In ấn, Nội thất), thanh toán 1 lần duy nhất bằng VietQR, nhưng hệ thống đám mây bên dưới phải giải quyết bài toán cực khó: **Làm sao giữ kho đa kho an toàn, chia đơn thành các lô giao riêng, xuất hóa đơn VAT riêng từng shop và tự động hoàn tác nếu có sự cố xảy ra** mà không làm khóa cứng database."*

### Bước 2: Demo trực tiếp các tính năng TMĐT (5 phút)
1. **Trải nghiệm mua hàng**: 
   - Đăng nhập tài khoản Khách hàng `u-sv-req` (Công ty Sao Việt).
   - Mở thanh tìm kiếm AI: Gõ *"Setup phòng in ấn và giấy tờ"* $\rightarrow$ AI gợi ý combo Máy in HP của Shop Minh Long và Giấy Double A của Shop An Phát.
   - Thêm vào giỏ hàng: Chỉ cho thầy cô thấy giỏ hàng gom nhóm rõ ràng theo 2 Shop.
   - Áp dụng Voucher sàn `OFFICEHUB10` và Voucher shop `ANPHAT50K`.
2. **Thanh toán VietQR động**:
   - Bấm Đặt hàng $\rightarrow$ Hiện mã **VietQR chuẩn Vietcombank** với số tiền chính xác và nội dung chuyển khoản tự động `DH O-xxx`.
   - Bấm nút mô phỏng *"Xác nhận đã chuyển khoản"*.
3. **Đồng bộ chuông báo Cửa hàng**:
   - Chuyển sang tab Cửa hàng An Phát: **Chuông reo 🔔**, popup đơn mới hiện lên.
   - Shop bấm đóng gói (`PACKING`), bàn giao vận chuyển (`IN_TRANSIT`) và bấm giao thành công kèm ảnh ký nhận POD.
   - Cho thầy cô xem: Hệ thống tự động xuất **Hóa đơn GTGT riêng của Shop An Phát** và ghi nhận doanh thu vào bảng Đối soát (đã trừ 5% hoa hồng sàn).

### Bước 3: Mổ xẻ Kiến trúc Điện toán đám mây & Tiêm lỗi (6 phút)
1. **Saga Orchestrator**:
   - Mở màn hình **Saga Inspector**: Cho thầy cô xem sơ đồ Step Functions điều phối chuỗi T0 $\rightarrow$ T5 với thời gian thực thi từng bước.
2. **Kịch bản tranh chấp tồn kho (Optimistic Concurrency Control)**:
   - Cho thầy cô xem kho mực in chỉ còn 5 hộp.
   - Chạy script bắn 20 request đồng thời $\rightarrow$ Chỉ đúng 2 đơn thành công, tồn kho còn 1, không bao giờ bị âm. Giải thích vai trò của `version` và `ConditionExpression`.
3. **Tiêm lỗi trực tiếp (Chaos Engineering)**:
   - Vào màn hình Admin, gạt công tắc `FAULT_INJECT=PAYMENT_FAIL`.
   - Bấm đặt hàng lại $\rightarrow$ Step Functions chuyển sang màu đỏ tại bước T3, tự động kích hoạt C2 (nhả kho) và C1 (hủy đơn). 
   - Mở bảng tồn kho: Chỉ cho thầy cô thấy số lượng tồn kho vẫn nguyên vẹn 100%, không bị treo kho ảo.

### Bước 4: Trả lời các câu hỏi phản biện thường gặp của Giảng viên

| Câu hỏi của Thầy/Cô | Cách trả lời tự tin & chuẩn xác |
|---|---|
| *Tại sao không dùng Transaction truyền thống (2PC) mà phải dùng Saga?* | Dạ thưa thầy/cô, trong mô hình Serverless và Microservices đa kho, mỗi dịch vụ có thể nằm ở các database riêng biệt hoặc liên kết với bên thứ ba (Cổng ngân hàng, Đối tác giao vận). Two-Phase Commit giữ khóa mạng (blocking lock) rất lâu, nếu mạng chập chờn sẽ gây nghẽn toàn bộ hệ thống và vi phạm định lý CAP. Saga giải quyết bằng chuỗi Local Transactions kết hợp hành động bù trừ (Compensating), giúp hệ thống đạt tính nhất quán cuối cùng (Eventual Consistency) mà không bao giờ bị nghẽn mạng. |
| *Nếu khách bấm liên tiếp 3 lần nút đặt hàng thì sao?* | Dạ thưa thầy/cô, hệ thống áp dụng cơ chế **Idempotency** thông qua thư viện AWS Lambda Powertools kết hợp bảng `Idempotency_Records`. Lần bấm đầu tiên sẽ khóa key trạng thái `IN_PROGRESS`. Hai lần bấm sau phát hiện key đã tồn tại thì lập tức trả về kết quả đã lưu mà không trừ kho hay thu tiền lần thứ hai. |
| *Hoa hồng sàn được tính và đối soát như thế nào?* | Dạ thưa thầy/cô, sàn hoạt động theo mô hình thu hộ. Khi khách thanh toán 100%, tiền về tài khoản sàn. Khi lô hàng của shop chuyển sang `DELIVERED`, hệ thống tự động tính: `net_payout = gross_amount - (gross_amount * commission_rate)`. Tiền được đưa vào bảng `Shop_Settlements` ở trạng thái `READY`. Admin sàn kiểm tra đối soát định kỳ và bấm giải ngân chuyển tiền cho shop. |
