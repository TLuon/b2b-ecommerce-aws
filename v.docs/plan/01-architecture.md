# 01 — Kiến trúc hệ thống Enterprise

## 1. Bối cảnh hệ thống (System Context)

Hệ thống hoạt động theo mô hình sàn TMĐT đa bên (Multi-sided Platform) liên kết 3 cổng nghiệp vụ độc lập với các dịch vụ hạ tầng đám mây và đối tác bên ngoài:

```mermaid
flowchart LR
    subgraph Portals["Ba Cổng Nghiệp Vụ Riêng Biệt"]
        Buyer["Khách hàng (Buyer Mall)<br/>Mua sắm đa shop, Tìm kiếm AI,<br/>Voucher, Quét VietQR, Ví sàn,<br/>Đấu thầu B2B, Chat, Khiếu nại"]
        Shop["3 Cửa hàng (Seller Center)<br/>An Phát / Minh Long / Hoàng Gia<br/>Chuông báo đơn mới 🔔, Đóng gói, Vận đơn,<br/>Kho hàng, Doanh thu & Đối soát 5%,<br/>Chào giá thầu, Chat với khách"]
        Admin["Quản trị Sàn (Platform Admin)<br/>Duyệt shop, Duyệt KYB, Hoa hồng,<br/>Giải ngân đối soát, Trọng tài khiếu nại,<br/>Saga Inspector, Data Lake SQL, Tiêm lỗi"]
    end

    OH(("OfficeHub B2B<br/>Enterprise Platform"))

    subgraph External["Dịch vụ Bên Ngoài & Hạ tầng Cloud"]
        Bank["Cổng Thanh Toán VietQR<br/>(Sinh mã QR động, Xác nhận chuyển khoản)"]
        Carrier["Đối tác Giao vận & Bằng chứng ảnh POD<br/>(Giao Hàng Nhanh / ViettelPost mock)"]
        EventBus["Amazon EventBridge<br/>(Hạ tầng hướng sự kiện Event-Driven)"]
        DataLake["Amazon S3 Data Lake + Athena SQL<br/>(Phân tích dữ liệu lớn & Báo cáo)"]
    end

    Buyer <-->|REST API + Webhook| OH
    Shop <-->|REST API + Realtime Bell| OH
    Admin <-->|REST API + CloudWatch| OH
    OH <-->|Sinh mã QR động & Webhook| Bank
    OH <-->|Tạo vận đơn & Tải ảnh ký nhận POD| Carrier
    OH -->|Bắn sự kiện nghiệp vụ| EventBus
    OH -->|Stream dữ liệu giao dịch| DataLake
```

---

## 2. Kiến trúc Đám Mây Serverless Đầy Đủ trên AWS

```mermaid
flowchart TB
    U([Người dùng: Khách hàng / Shop / Admin])

    subgraph Edge["1. Tầng Biên & An Ninh (Edge & Security)"]
        WAF[AWS WAF<br/>Chống DDoS, Rate Limiting, Chặn SQLi/XSS]
        CF[Amazon CloudFront CDN<br/>Phân phối tĩnh & Cache mép]
        S3_WEB[(S3 Bucket: Static Web SPA)]
    end

    subgraph Auth["2. Tầng Xác Thực (Identity & Auth)"]
        COG[Amazon Cognito User Pool<br/>Groups: REQUESTER, APPROVER, SHOP_OWNER, PLATFORM_ADMIN]
    end

    subgraph API["3. Tầng API & Bộ Nhớ Đệm (API Gateway & Cache)"]
        APIGW[Amazon API Gateway HTTP API<br/>JWT Authorizer + CORS]
        REDIS[(Amazon ElastiCache Redis<br/>Cache danh mục, Session giỏ, Rate limit)]
    end

    subgraph Compute["4. Tầng Xử Lý (Serverless Compute)"]
        L_CORE["Lambda Nghiệp Vụ TMĐT:<br/>Products, Shops, Cart, KYB, Credit,<br/>Vouchers, Wallet, B2B Tenders, Chat"]
        L_VQR["Lambda VietQR & Webhook"]
        L_NOTIF["Lambda Chuông Báo Realtime"]
        L_SAGA["Lambda Saga Điều Phối:<br/>T0, T1, T2, T3, T4, T5, C3, C2, C1"]
    end

    subgraph Orch["5. Bộ Điều Phối Giao Dịch Phân Tán (Saga Orchestrator)"]
        SFN{{AWS Step Functions Standard<br/>CheckoutSaga}}
    end

    subgraph EventStream["6. Tầng Hướng Sự Kiện & Dữ Liệu Lớn (Event-Driven & Big Data)"]
        EB[Amazon EventBridge Event Bus<br/>order.placed, payment.confirmed, order.delivered]
        DDB_STR[DynamoDB Streams<br/>Change Data Capture - CDC]
        FIREHOSE[Kinesis Data Firehose]
        S3_LAKE[(Amazon S3 Data Lake<br/>Dữ liệu Parquet)]
        ATHENA[Amazon Athena Serverless SQL<br/>Báo cáo kinh doanh toàn sàn]
    end

    subgraph Data["7. Tầng Cơ Sở Dữ Liệu (DynamoDB - 23 Bảng)"]
        DDB[(Amazon DynamoDB On-Demand<br/>Companies, Users, Shops, Products, Orders, Items,<br/>Stock, Reservations, Payments, Vouchers, Wallets,<br/>Tenders, Chats, Reviews, Tickets, Events...)]
    end

    subgraph Ops["8. Vận Hành, Giám Sát & Phục Hồi (Resilience & Ops)"]
        CW[CloudWatch Dashboard, Logs Insights & Alarms]
        DLQ[(Amazon SQS DLQ<br/>MANUAL_RECOVERY)]
        SNS[Amazon SNS Email Alerts]
        KMS[AWS KMS<br/>Mã hóa dữ liệu tĩnh]
        SM[AWS Secrets Manager<br/>Lưu trữ khóa bí mật Webhook]
    end

    U --> WAF --> CF --> S3_WEB
    U -->|REST API + JWT| APIGW
    APIGW --> COG
    APIGW <--> REDIS
    APIGW --> L_CORE & L_VQR & L_NOTIF
    L_CORE -->|Bắt đầu Checkout| SFN
    L_VQR -->|Xác nhận thanh toán| SFN
    SFN --> L_SAGA
    L_SAGA --> DDB
    L_CORE & L_VQR & L_NOTIF --> DDB
    DDB --> DDB_STR --> FIREHOSE --> S3_LAKE --> ATHENA
    L_SAGA -->|Phát sự kiện| EB
    EB --> L_NOTIF & SNS
    L_SAGA -.Bù trừ lỗi.-> DLQ --> SNS
    SFN & L_SAGA --> CW
    DDB -.Mã hóa.-> KMS
    L_VQR -.Đọc Secret.-> SM
```

---

## 3. Các Luồng Nghiệp Vụ Chi Tiết (Detailed Sequence Diagrams)

### Luồng 1: Đặt hàng Đa Shop, Saga Step Functions & Chuông báo Realtime
Khách hàng mua hàng từ 3 shop, thanh toán bằng VietQR động, cửa hàng nhận chuông báo tức thì:

```mermaid
sequenceDiagram
    autonumber
    actor B as Khách mua hàng
    participant FE as Web App
    participant AG as API Gateway
    participant SFN as Step Functions
    participant L_T as Lambda Saga
    participant DB as DynamoDB
    participant EB as EventBridge
    actor S as 3 Cửa hàng

    B->>FE: Bỏ sản phẩm 3 shop vào giỏ, áp mã Voucher, bấm "Đặt hàng"
    FE->>AG: POST /orders/checkout (Idempotency-Key)
    AG->>SFN: StartExecution(CheckoutSaga)
    SFN->>L_T: T1: Tạo đơn PENDING_SAGA
    SFN->>L_T: T2: TransactWriteItems giữ kho toàn bộ SKU của 3 shop (Optimistic Lock)
    SFN->>EB: Phát sự kiện "order.pending_payment"
    EB-->>S: 🔔 Chuông báo reo & Popup: "Có đơn hàng mới cần xử lý!"
    SFN->>FE: Trả thông tin VietQR động (STK, Số tiền sau voucher, Memo DH-xxx)
    B->>FE: Quét mã VietQR trên App Ngân hàng
    FE->>AG: POST /orders/{id}/confirm-transfer
    AG->>SFN: T3: Hoàn tất thanh toán VietQR (PIVOT)
    SFN->>L_T: T4: Tách 3 lô giao riêng cho 3 shop
    SFN->>L_T: T5: CONFIRMED, chuyển trạng thái giữ kho sang COMMITTED
    SFN->>EB: Phát sự kiện "order.confirmed"
```

---

### Luồng 2: Flash Sale Giờ Vàng & Xử Lý Tải Đột Biến (High-Concurrency Lock)
Trường hợp 100 khách hàng cùng lúc tranh mua 10 sản phẩm Flash Sale:

```mermaid
sequenceDiagram
    autonumber
    actor Users as 100 Khách hàng đồng thời
    participant WAF as AWS WAF (Rate Limiting)
    participant Redis as ElastiCache Redis
    participant L as Lambda Checkout
    participant DDB as DynamoDB (Stock Table)

    Users->>WAF: Gửi đồng thời 100 request mua hàng Flash Sale
    WAF->>WAF: Kiểm tra Rate Limiting (Chặn IP spam bot)
    WAF->>Redis: Đọc nhanh số lượng Flash Sale còn lại từ In-Memory
    alt Đã hết quota Flash Sale
        Redis-->>Users: 422 FLASH_SALE_SOLD_OUT (Từ chối ngay tại RAM trong < 2ms)
    else Còn quota
        Redis->>L: Chuyển tiếp request hợp lệ
        L->>DDB: TransactWriteItems với ConditionExpression: available_qty >= :q AND version = :ver
        alt Request đến trước
            DDB-->>L: Ghi thành công, version tăng lên version + 1
            L-->>Users: 202 Accepted (Mua thành công)
        else Request đến sau (xung đột version)
            DDB-->>L: TransactionCanceledException
            L->>DDB: Đọc lại tồn kho mới nhất
            L-->>Users: 409 Xung đột phiên bản / Hết hàng
        end
    end
```

---

### Luồng 3: Đấu Thầu Ngược B2B (Reverse Auction / E-Procurement)
Doanh nghiệp đăng bài toán thầu lớn, các shop vào chào giá cạnh tranh:

```mermaid
sequenceDiagram
    autonumber
    actor B as Doanh nghiệp mua hàng
    participant AG as API Gateway
    participant DB as DynamoDB
    actor S1 as Shop An Phát
    actor S2 as Shop Hoàng Gia

    B->>AG: POST /tenders (Yêu cầu: 300 ghế công thái học, giao trước ngày 20, ngân sách max 800tr)
    AG->>DB: Lưu B2B_Tenders (Trạng thái OPEN_BIDDING)
    DB-->>S1: Thông báo có gói thầu mới mở
    DB-->>S2: Thông báo có gói thầu mới mở
    S1->>AG: POST /tenders/{id}/bid (Chào giá 750 triệu, bảo hành 2 năm)
    S2->>AG: POST /tenders/{id}/bid (Chào giá 720 triệu, bảo hành 3 năm)
    B->>AG: GET /tenders/{id}/bids (Xem bảng so sánh giá và năng lực)
    B->>AG: POST /tenders/{id}/award (Chốt trao thầu cho Shop Hoàng Gia)
    AG->>DB: Trạng thái thầu chuyển AWARDED, tự động tạo Đơn hàng / Hợp đồng điện tử
```

---

### Luồng 4: Hậu Mãi, Khiếu Nại & Hoàn Tiền Tức Thì Vào Ví Sàn
Khách hàng báo hàng bị vỡ, Admin phân xử hoàn tiền trực tiếp vào Ví số dư:

```mermaid
sequenceDiagram
    autonumber
    actor B as Khách hàng
    actor S as Cửa hàng
    actor A as Admin Sàn (Trọng tài)
    participant AG as API Gateway
    participant DB as DynamoDB

    B->>AG: POST /orders/{id}/support-tickets (Kèm ảnh hàng bị vỡ, yêu cầu bồi thường 500k)
    AG->>DB: Tạo Support_Tickets (Trạng thái OPEN)
    DB-->>S: Thông báo Cửa hàng vào giải trình
    S->>AG: Cửa hàng xác nhận lỗi do đóng gói, đồng ý hỗ trợ
    A->>AG: PATCH /admin/support-tickets/{id}/resolve (Duyệt bồi thường 500.000đ)
    AG->>DB: Cộng 500.000đ vào Customer_Wallets của Khách
    AG->>DB: Trừ 500.000đ từ Shop_Settlements của Cửa hàng
    DB-->>B: Thông báo: "Ví OfficeHub của bạn đã được cộng 500.000đ!"
```

---

## 4. Bảng Quyết Định Kiến Trúc Mở Rộng (ADR Matrix)

| ID | Quyết định kiến trúc | Lý do lựa chọn | Đánh đổi & Giải pháp |
|---|---|---|---|
| **ADR-01** | Step Functions Standard | Quản lý tập trung chuỗi Saga, hỗ trợ `.waitForTaskToken` cho thanh toán và trực quan hóa khi demo đồ án | Chi phí cao hơn Express nhưng nằm trọn trong 4.000 transition miễn phí/tháng của AWS |
| **ADR-02** | Thanh toán VietQR động | Chuẩn ngân hàng Việt Nam, không cần pháp nhân cổng thanh toán thật, sinh mã QR tự động theo số tiền và memo | Cần nút xác nhận mô phỏng để phục vụ việc chấm đồ án |
| **ADR-03** | Event-Driven (EventBridge) | Phân tách (decouple) hoàn toàn các dịch vụ phụ trợ (thông báo chuông, gửi email, cập nhật CDP) khỏi luồng đặt hàng chính | Độ trễ lan truyền vài chục mili-giây, hoàn toàn chấp nhận được |
| **ADR-04** | Caching đa tầng (Redis + CloudFront) | Tăng tốc độ đọc dữ liệu lên dưới 2ms, giảm 90% tải và chi phí đọc DynamoDB | Cần cơ chế xóa cache (cache invalidation) khi giá hoặc tồn kho thay đổi |
| **ADR-05** | Optimistic Concurrency Control | Chống bán âm kho khi tải đồng thời mà không làm nghẽn I/O cơ sở dữ liệu | Cần logic đọc lại số tồn mới nhất khi có xung đột version |
| **ADR-06** | Data Lake (S3 + Athena SQL) | Cho phép chạy truy vấn phân tích SQL trên dữ liệu lớn mà không cần dựng cụm Data Warehouse tốn kém | Dữ liệu stream từ DynamoDB sang S3 có độ trễ khoảng 1 phút |
| **ADR-07** | An ninh đa lớp (WAF + KMS) | Chống DDoS, Rate Limiting chặn bot cào dữ liệu và mã hóa toàn bộ dữ liệu tài chính nhạy cảm | Cần cấu hình rule WAF cẩn thận để không chặn nhầm người dùng thật |
| **ADR-08** | DynamoDB TTL tự hủy dữ liệu tạm | Tự động dọn dẹp các bản ghi giữ hàng quá hạn và bản ghi chống trùng mà tốn **0 WCU** | Quá trình xóa vật lý của AWS có thể trễ vài giờ, do đó code luôn lọc `expires_at > now` |
| **ADR-09** | Khôi phục thảm họa (Multi-AZ & PITR) | Đảm bảo hệ thống tự động chịu lỗi xuyên trung tâm dữ liệu và có thể khôi phục dữ liệu về bất kỳ giây nào trong 35 ngày | Bật PITR có chi phí lưu trữ bản snapshot nhỏ |
| **ADR-10** | Infrastructure as Code (AWS SAM) | Định nghĩa toàn bộ hệ thống bằng mã nguồn, đảm bảo tính tái lập 100% khi triển khai | Cần viết template YAML chuẩn xác từng tham số |
