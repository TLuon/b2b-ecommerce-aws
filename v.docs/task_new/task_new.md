# TASK NEW — Đặc tả Toàn diện Hệ thống OfficeHub B2B Enterprise (Đăng nhập, 3 Portal, Duyệt Shop/Sản phẩm, Upload Ảnh, VietQR, Hóa đơn & Phân định TMĐT vs Cloud)

> **Mục tiêu tài liệu:** Đây là tài liệu đặc tả tổng thể và chi tiết nhất cho giai đoạn phát triển hoàn chỉnh dự án **OfficeHub B2B Enterprise** trên nhánh `dev`, bao quát toàn bộ:
> - Hệ thống tài khoản, đăng nhập/đăng ký (Khách hàng & Shop mới) và Trang Khách công khai.
> - Danh sách **đầy đủ từng trang, từng button, bộ lọc, phân trang (pagination)** và **luồng hoạt động liên kết chéo** giữa Khách hàng ↔ 3 Shop ↔ Admin Sàn.
> - Quy trình **Shop đăng sản phẩm & Admin kiểm duyệt sản phẩm/Shop**, cơ chế **Upload & lưu trữ hình ảnh** (Local & AWS S3/CloudFront).
> - Công thức **tính tiền 4 tầng + VAT + Voucher**, quy trình **thanh toán chuyển khoản VietQR (Vietcombank — `9344566957` — `TRAN THANH LUON`)**, và **nơi lưu trữ hóa đơn, mã đơn, mã sản phẩm**.
> - Phân định rạch ròi **phần nào là Thương mại điện tử (E-Commerce)**, **phần nào là Điện toán đám mây (Cloud Computing / AWS)**.

---

## 1. Tổng quan Kiến trúc 4 Khu vực (Portals) & Quy tắc Phân trang chung

Thay vì hiển thị chung toàn bộ menu Buyer + Seller + Admin trên một thanh như hiện tại, ứng dụng được tách thành **4 Khu vực độc lập** theo trạng thái đăng nhập và vai trò (`Role`):

| Khu vực | Ai được truy cập? | Route gốc | Thanh điều hướng (Header/Sidebar) |
| :--- | :--- | :--- | :--- |
| **0. Trang Khách & Xác thực** | Chưa đăng nhập (Guest) | `/`, `/shops`, `/shops/:shopId`, `/products/:sku`, `/login`, `/register`, `/register-shop` | Logo + Ô tìm kiếm + Danh mục 3 Shop + Nút `Mở Shop bán hàng` + Icon Giỏ hàng + Nút `Đăng nhập` / `Đăng ký`. |
| **1. Portal Khách hàng B2B** | `REQUESTER`, `APPROVER`, `ACCOUNTANT`, `COMP_ADMIN` | `/catalog`, `/shops/:shopId`, `/products/:sku`, `/cart`, `/checkout`, `/orders`, `/purchase-requests`, `/wallet`, `/tenders`, `/post-sale`, `/profile` | Chỉ hiện menu mua sắm, giỏ hàng, đơn hàng, duyệt PR, ví & công nợ, đấu thầu, hậu mãi, **Chuông thông báo Khách hàng**, hồ sơ/địa chỉ (`/profile`), chat với Shop, và nút `Đăng xuất`. |
| **2. Portal Chủ Shop** | `SHOP_OWNER` (3 Shop có sẵn + Shop mới được duyệt) | `/seller/dashboard`, `/seller/products`, `/seller/inventory`, `/seller/orders`, `/seller/vouchers`, `/seller/tenders`, `/seller/chat`, `/seller/settlements`, `/seller/profile` | Sidebar riêng của Shop đang đăng nhập (chỉ đọc/ghi dữ liệu có `shop_id` của chính mình), cấu hình Gian hàng (`/seller/profile`), kèm **Chuông thông báo đơn mới**. |
| **3. Portal Admin Sàn** | `PLATFORM_ADMIN` (1 tài khoản duy nhất) | `/admin/dashboard`, `/admin/kyb`, `/admin/shops`, `/admin/product-approvals`, `/admin/orders`, `/admin/disputes`, `/admin/settlements`, `/admin/cloud-ops` | Sidebar quản trị toàn sàn: duyệt công ty, duyệt Shop, duyệt sản phẩm, trọng tài tranh chấp, chi trả đối soát, Cloud Ops / Saga / Athena SQL. |

### Quy chuẩn Phân trang (Pagination), Lọc & Sắp xếp thống nhất toàn hệ thống
Mọi API trả về danh sách đều hỗ trợ tham số chuẩn:
- Query params: `?page=1&pageSize=12&search=...&status=...&sortBy=...&sortDir=desc`
- Response chuẩn:
  ```json
  {
    "items": [],
    "pagination": {
      "page": 1,
      "pageSize": 12,
      "totalItems": 48,
      "totalPages": 4,
      "hasPrev": false,
      "hasNext": true
    }
  }
  ```
- **Quy ước kích thước trang (`pageSize`) trên UI:**
  - Lưới sản phẩm (Trang Khách / Catalog / Gian hàng Shop): **`12` sản phẩm / trang** (4 cột × 3 hàng trên desktop), có thanh số trang `[Trước] [1] [2] [3] ... [Sau]` + bộ chọn sắp xếp (`Mới nhất`, `Giá tăng dần`, `Giá giảm dần`, `Bán chạy`).
  - Bảng dữ liệu quản trị (Đơn hàng, Sản phẩm của Shop, Duyệt sản phẩm, Duyệt Shop, KYB, PR, Đấu thầu, Đối soát, Hóa đơn): **`10` dòng / trang**, có bộ chọn hiển thị `10 / 20 / 50 dòng`, ô tìm kiếm theo mã (`Mã đơn`, `SKU`, `Tên Shop`, `MST`), và tab lọc trạng thái kèm badge đếm số lượng (VD: `Chờ duyệt (3)`).

---

## 2. Hệ thống Tài khoản, Đăng ký & Phân quyền (Xây dựng trước tiên)

### 2.1. Dữ liệu Tài khoản Seed sẵn (1 Admin + 3 Shop + Khách hàng mẫu)

| Vai trò | Email đăng nhập | Mật khẩu | Mã định danh | Trạng thái & Mô tả |
| :--- | :--- | :--- | :--- | :--- |
| **Admin Sàn (1 TK)** | `admin@officehub.vn` | `123456` | `u-platform` (`PLATFORM_ADMIN`) | Toàn quyền duyệt KYB, duyệt Shop mới, duyệt sản phẩm, khóa Shop, trọng tài hoàn tiền, payout, Chaos & Athena. |
| **Chủ Shop 1** | `anphat@officehub.vn` | `123456` | `u-ap-owner` (`SHOP-ANPHAT`) | **An Phát Paper & Stationery** — Văn phòng phẩm, giấy in, bút viết. |
| **Chủ Shop 2** | `minhlong@officehub.vn` | `123456` | `u-ml-owner` (`SHOP-MINHLONG`) | **Minh Long Printing Supplies** — Máy in, mực in, thiết bị in ấn. |
| **Chủ Shop 3** | `hoanggia@officehub.vn` | `123456` | `u-hg-owner` (`SHOP-HOANGGIA`) | **Hoàng Gia Office Furniture** — Bàn ghế công thái học, nội thất văn phòng. |
| **Khách hàng 1 (Requester)** | `muahang@saoviet.vn` | `123456` | `u-sv-req` (`COMP-001`) | Công ty TNHH Phần mềm Sao Việt (`VERIFIED`, Net-30 100tr, tự duyệt ≤ 5tr). |
| **Khách hàng 2 (Approver)** | `duyet@saoviet.vn` | `123456` | `u-sv-appr` (`COMP-001`) | Trưởng phòng duyệt PR của Sao Việt (không giới hạn hạn mức duyệt). |
| **Khách hàng 3 (Kế toán)** | `ketoan@saoviet.vn` | `123456` | `u-sv-acc` (`COMP-001`) | Xem hóa đơn VAT, ví doanh nghiệp, công nợ Net-30. |
| **Khách hàng 4 (Bình Minh)** | `binhminh@company.vn` | `123456` | `u-bm-req` (`COMP-002`) | Công ty CP Bình Minh (`VERIFIED`, VietQR/Ví). |
| **Khách hàng 5 (Chờ KYB)** | `tanphat@company.vn` | `123456` | `u-tp-admin` (`COMP-003`) | Công ty Tân Phát (`PENDING_KYB` — để demo luồng Admin duyệt KYB). |

### 2.2. API & Logic Xác thực (`backend/api/auth.py`)
- `POST /api/v1/auth/login`: Nhận `{ email, password }` → kiểm tra `password_hash` (bcrypt/sha256) trong `B2B_Users` → trả về `{ accessToken (JWT), user: { userId, email, fullName, role, companyId, shopId, kybStatus, shopStatus } }`.
- `POST /api/v1/auth/register`: **Đăng ký Khách hàng B2B mới** → Nhập Họ tên, Email, Mật khẩu, Tên Công ty, MST, Địa chỉ, Ảnh GPKD (tùy chọn) → Tạo bản ghi trong `B2B_Companies` (`kyb_status="PENDING_KYB"`, `credit_limit=0`), `B2B_Users` (`role="COMP_ADMIN"`), và `Customer_Wallets` (`balance=0`, `membership_tier="SILVER"`).
- `POST /api/v1/auth/register-shop`: **Đăng ký Mở Shop mới** → Nhập Tên Shop, Email chủ Shop, Mật khẩu, MST, Ngành hàng, Địa chỉ kho, Thông tin tài khoản ngân hàng nhận đối soát, Upload Logo + Banner + Ảnh GPKD → Tạo `Shops` (`status="PENDING_APPROVAL"`) + `B2B_Users` (`role="SHOP_OWNER"`). Shop mới **chưa thể bán hàng** cho đến khi Admin bấm `Duyệt Shop`.
- `GET /api/v1/auth/me`: Lấy thông tin phiên đăng nhập hiện tại từ JWT Token (`Authorization: Bearer <token>`) và đồng bộ live `kyb_status` / `shop_status` từ DB.

---

## 3. Thiết kế Chi tiết Từng Trang, Từng Button & Luồng Liên kết (Tâm điểm dự án)

### 3.1. Khu vực 0 — Trang Khách (Guest) & Xác thực

#### A. Trang Chủ Khách (`/` — Không cần đăng nhập)
- **Giao diện:** Banner chính sàn OfficeHub B2B + Dải **Flash Sale đang diễn ra** (có đồng hồ đếm ngược, thanh tiến độ suất còn lại) + **Khu vực 3 Shop nổi bật** (Logo, Banner, mô tả, số lượng sản phẩm, đánh giá sao) + **Lưới Sản phẩm nổi bật** (ảnh thật, tên SKU, tên Shop, giá gốc, giá sỉ thấp nhất, MOQ, tồn kho) có phân trang `12 SP/trang`.
- **Các Button & Hành động:**
  1. `Tìm kiếm` / `Tìm bằng AI` (gọi `GET /api/v1/products?search=...` hoặc `POST /api/v1/ai/search`).
  2. `Xem Gian hàng Shop` (trên thẻ 3 Shop) → Chuyển sang `/shops/{shopId}`.
  3. `Xem Chi tiết` (trên thẻ sản phẩm) → Chuyển sang `/products/{skuCode}`.
  4. `Thêm vào giỏ hàng` / `Săn Flash Sale`:
     - **Nếu chưa đăng nhập:** Lưu tạm `pendingAction = { type: "ADD_TO_CART", skuCode, qty }` → **Mở Popup Modal Đăng nhập / Đăng ký nhanh**. Sau khi đăng nhập thành công → tự động thêm món đó vào giỏ hàng, cập nhật badge giỏ hàng và hiện thông báo thành công.
     - **Nếu đã đăng nhập:** Thêm thẳng vào giỏ và gọi `POST /api/v1/carts/price`.
  5. `Mở Shop bán hàng` → Chuyển sang `/register-shop`.
  6. `Đăng nhập` / `Đăng ký` → Mở `/login` hoặc `/register`.

#### B. Trang Gian hàng từng Shop (`/shops/:shopId` — Xem được cả khi chưa đăng nhập)
- **Giao diện:** Ảnh Banner & Logo Shop, Tên Shop, MST, Địa chỉ kho, Tỷ lệ phản hồi, Số sản phẩm đang bán, Danh sách Voucher của Shop, Bộ lọc danh mục + Lưới sản phẩm riêng của Shop đó (chỉ hiện sản phẩm có `approval_status="APPROVED"` và `shop.status="ACTIVE"`), phân trang `12 SP/trang`.
- **Các Button:** `Lọc theo danh mục`, `Sắp xếp giá`, `Lưu Voucher Shop` (yêu cầu login), `Chat ngay với Shop` (yêu cầu login), `Xem chi tiết`, `Thêm vào giỏ` (chưa login → bật Popup Login).

#### C. Trang Chi tiết Sản phẩm (`/products/:skuCode` — Xem được cả khi chưa đăng nhập)
- **Giao diện:** Thư viện ảnh sản phẩm (ảnh chính + ảnh phụ zoom được), Tên sản phẩm, Mã `SKU`, Tên Shop + Link sang Gian hàng Shop, Trạng thái tồn kho (`Còn X sản phẩm`), **Bảng giá sỉ 4 bậc theo số lượng** (VD: 1–19: 95.000đ, 20–49: 90.000đ, 50+: 85.000đ), MOQ tối thiểu, Bước nhảy số lượng (`order_increment`), Thuế suất VAT, Mô tả chi tiết, **Khu vực Đánh giá 1–5 sao** từ người mua đã nhận hàng (có phân trang 5 đánh giá/trang), và **Sản phẩm thường mua kèm** (`GET /api/v1/recommendations/frequently-bought-together`).
- **Các Button:** `-` / `+` chọn số lượng (nhảy đúng theo `order_increment`, không thấp hơn `MOQ`), `Thêm vào giỏ hàng` (chưa login → Popup Login), `Mua ngay` (chưa login → Popup Login, đăng nhập xong chuyển thẳng `/cart`), `Chat hỏi Shop về mã SKU này`.

#### D. Trang Đăng nhập (`/login`), Đăng ký Khách (`/register`), Đăng ký Shop (`/register-shop`) & Login Popup
- **Login Popup & `/login`:**
  - Input Email, Mật khẩu, nút `Đăng nhập`, link `Chưa có tài khoản? Đăng ký Khách hàng` và `Đăng ký mở Shop`.
  - *(Hỗ trợ thêm 1 khu vực nhỏ "Tài khoản Demo nhanh" có 5 nút điền nhanh: Admin, Shop An Phát, Shop Minh Long, Shop Hoàng Gia, Khách Sao Việt để giảng viên/nhóm test nhanh khi bảo vệ).*
  - **Luồng sau khi bấm `Đăng nhập`:** Lưu JWT + User vào `authStore` → Nếu có `pendingAction` (vừa bấm thêm giỏ ở Trang Khách) thì thực thi ngay → Điều hướng theo Role (`PLATFORM_ADMIN` → `/admin/dashboard`, `SHOP_OWNER` → `/seller/dashboard`, Buyer → trang đang xem hoặc `/catalog`).
- **`/register` (Khách hàng B2B):** Form tạo Công ty + Tài khoản → Bấm `Đăng ký ngay` → Tự đăng nhập vào Portal Khách hàng (hiển thị banner: *"Tài khoản đang chờ Admin duyệt KYB — bạn có thể mua ngay bằng VietQR, sau khi duyệt KYB sẽ mở khóa Công nợ Net-30 & Đấu thầu RFQ"*).
- **`/register-shop` (Mở Shop mới):** Form điền thông tin Shop + Upload Logo, Banner, Giấy phép kinh doanh → Bấm `Gửi hồ sơ mở Shop` → Hiện trang thông báo *"Hồ sơ Shop đang chờ Admin kiểm duyệt"* + đẩy hồ sơ sang trang **Duyệt Shop** của Admin.

---

### 3.2. Khu vực 1 — Portal Khách hàng B2B (Đã đăng nhập)

#### A. Trang Giỏ hàng Đa Shop (`/cart`)
- **Giao diện:** Danh sách sản phẩm được **tự động gom nhóm theo từng Shop** (Mỗi Shop 1 khung riêng có Logo & Tên Shop).
- **Logic & Các Button chi tiết:**
  1. Checkbox `Chọn tất cả` / `Chọn theo từng Shop` / `Chọn từng sản phẩm`.
  2. Nút `-` / `+` và ô nhập số lượng: Tự động kiểm tra `qty >= moq`, `(qty - moq) % order_increment == 0`, và `qty <= available_qty`. Sai quy tắc → hiện cảnh báo đỏ và khóa nút thanh toán.
  3. Nút `Xóa món` (từng dòng) và `Xóa tất cả món của Shop`.
  4. Ô nhập / chọn **Voucher của từng Shop** (VD: `ANPHAT50K`) + Ô chọn **Voucher toàn sàn** (VD: `OFFICEHUB10`) → Bấm `Áp dụng Voucher` gọi `POST /api/v1/carts/price` (Contract C1) tính lại tiền tức thì.
  5. Bảng tổng kết bên phải: `Tạm tính (trước VAT)` + `Thuế VAT (8%/10%)` − `Giảm giá Voucher Shop` − `Giảm giá Voucher Sàn` = **`Tổng thanh toán (VNĐ)`**.
  6. Nút hành động chính:
     - Nếu `role == REQUESTER` và `grandTotal > autoApproveLimit` → Hiện nút **`Gửi Yêu cầu Mua hàng (PR)`** (`POST /api/v1/purchase-requests`) → Chuyển sang trang theo dõi PR và báo cho `APPROVER`.
     - Ngược lại → Hiện nút **`Tiến hành Thanh toán`** → Chuyển sang `/checkout`.

#### B. Trang Thanh toán & Chuyển khoản VietQR (`/checkout`)
- **Giao diện:** Thông tin công ty nhận hàng, địa chỉ giao, danh sách hàng chia theo từng Shop (hiển thị rõ đơn hàng sẽ được tách thành bao nhiêu vận đơn), và **3 thẻ chọn Phương thức Thanh toán**:
  1. **Chuyển khoản Ngân hàng qua VietQR (Khuyên dùng cho mọi tài khoản, kể cả `PENDING_KYB`)**
  2. **Ví OfficeHub B2B** (hiển thị số dư hiện tại; khóa nếu số dư < `grandTotal`)
  3. **Công nợ Doanh nghiệp Net-30** (hiển thị hạn mức khả dụng; khóa nếu `kyb_status != VERIFIED` hoặc thiếu hạn mức)
- **Các Button & Luồng hoạt động:**
  1. Bấm **`Xác nhận Đặt hàng`** → Gửi `POST /api/v1/orders/checkout` kèm `Idempotency-Key` (chống bấm đúp).
  2. **Nếu chọn VietQR:**
     - Hệ thống chạy Saga `T0 → T1 (PENDING) → T2 (Giữ tồn kho 15 phút) → T3 (AWAITING_TRANSFER)` và hiển thị **Màn hình Thanh toán VietQR**:
       - Mã QR động quét được ngay bằng app ngân hàng thật:
         - **Ngân hàng:** Vietcombank (`VCB`)
         - **Số tài khoản:** `9344566957`
         - **Chủ tài khoản:** `TRAN THANH LUON`
         - **Số tiền:** đúng `grandTotal` (tự động điền sẵn trong mã QR)
         - **Nội dung chuyển khoản:** đúng **Mã đơn hàng** (VD: `O-20261215-A1B2`)
       - Đồng hồ đếm ngược 15 phút giữ kho + Nút `Sao chép STK`, `Sao chép nội dung CK`.
       - Nút **`Tôi đã chuyển khoản (Xác nhận thanh toán)`** → Gọi `POST /api/v1/orders/{orderId}/confirm-transfer` (hoặc Webhook `POST /api/v1/webhooks/payment`) → Saga chạy tiếp `T4 (Tạo vận đơn từng Shop) → T5 (CONFIRMED + Bắn Chuông báo Shop + EventBridge C3 cộng điểm Loyalty)`.
       - Nút **`Hủy giao dịch`** → Giải phóng tồn kho (`C2`) & Hủy đơn (`C1`).
  3. **Nếu chọn Ví hoặc Net-30:** Saga chạy thẳng `T0 → T5`, hiển thị bảng tiến trình Saga trực quan (`SagaTracePanel`) và chuyển sang chi tiết đơn hàng.

#### C. Trang Lịch sử Đơn hàng & Hóa đơn VAT (`/orders`, phân trang `10 đơn/trang`)
- **Bộ lọc:** Tab trạng thái (`Tất cả`, `Chờ chuyển khoản`, `Đã xác nhận`, `Đang giao`, `Hoàn thành`, `Đã hủy`), ô tìm theo `Mã đơn hàng` / `Mã SKU`.
- **Các Button trên từng đơn:** `Xem chi tiết đơn & Vận đơn từng Shop`, `Quét lại VietQR` (nếu đang `AWAITING_TRANSFER`), **`Hủy đơn hàng`** (chỉ hiện khi đơn còn `AWAITING_TRANSFER` hoặc `CONFIRMED` trước khi Shop giao vận — tự chạy bù trừ Saga `C3 → C2 → C1`: hoàn tiền Ví / nhả hạn mức Net-30 + trả tồn kho + báo hủy sang Shop), **`Xem & In / Tải Hóa đơn VAT (PDF)`** (khi Shop đã bấm `DELIVERED`), `Đánh giá sản phẩm` (chỉ mở khi đã giao), `Mở khiếu nại / Trả hàng (RMA)`, `Mua lại (Thêm lại vào giỏ)`.

#### D. Các trang B2B nâng cao khác của Buyer (đều có phân trang 10 dòng/trang)
- **Duyệt PR (`/purchase-requests`):** Tab `Chờ duyệt` / `Đã duyệt` / `Từ chối`; `APPROVER` có nút `Phê duyệt (Tự động Checkout)` và `Từ chối (nhập lý do)`.
- **Đấu thầu ngược RFQ (`/tenders`):** Nút `Tạo gói thầu mới` (chỉ `VERIFIED`), bảng gói thầu phân trang, vào chi tiết xem xếp hạng báo giá từ các Shop → nút `Trao thầu (Award)` tự tạo đơn hàng (`O-TND-...`).
- **Ví B2B, Nạp tiền & Công nợ Net-30 (`/wallet`):**
  - Hiển thị Số dư ví, Hạng thành viên (`SILVER`/`GOLD`/`PLATINUM`), Công nợ Net-30 (`Hạn mức`, `Đang khóa`, `Đã dùng`, `Khả dụng`).
  - Nút **`Nạp tiền vào Ví (Top-up)`** → nhập số tiền → sinh mã **VietQR Vietcombank (`9344566957` — `TRAN THANH LUON`, nội dung `TOPUP-{companyId}-{code}`)** → xác nhận xong cộng ngay vào `Customer_Wallets` & ghi `Wallet_Transactions`.
  - Nút **`Thanh toán Công nợ Net-30`** → thanh toán phần `used_credit` qua VietQR hoặc Ví để giải phóng hạn mức tín dụng cho kỳ tiếp theo.
  - Lịch sử giao dịch Ví (phân trang `10 GD/trang`), Kho Voucher đã lưu.
- **Hồ sơ Tài khoản, Sổ Địa chỉ & Thông tin xuất Hóa đơn VAT (`/profile`):**
  - Quản lý danh sách **Địa chỉ nhận hàng / Kho chi nhánh** (Thêm / Sửa / Xóa / Đặt mặc định để chọn nhanh ở `/checkout`).
  - Cập nhật **Thông tin xuất Hóa đơn VAT** (Tên công ty, MST, Địa chỉ thuế, Email nhận hóa đơn) và chức năng **Đổi mật khẩu**.
- **Chuông Thông báo Khách hàng (Header):** Nhận thông báo tức thì khi Admin duyệt KYB, Approver duyệt/từ chối PR, Shop gửi báo giá RFQ, Shop cập nhật giao hàng, hoặc Admin duyệt hoàn tiền khiếu nại.
- **Hậu mãi & Khiếu nại (`/post-sale`):** Danh sách phiếu khiếu nại RMA & Đánh giá đã gửi (phân trang), xem phản hồi từ Shop và phán quyết hoàn tiền từ Admin.
- **Trợ lý AI & Chat nổi (Widget):** Chat trực tiếp với từng Shop (đính kèm mã SKU) và AI Procurement Copilot (nhập ngân sách → 1-Click thêm giỏ).

---

### 3.3. Khu vực 2 — Portal Chủ Shop (3 Tài khoản riêng + Shop mới được duyệt)

> **Nguyên tắc cách ly dữ liệu:** Khi `anphat@officehub.vn` đăng nhập, mọi API chỉ truy vấn và thao tác trên `shop_id = "SHOP-ANPHAT"`. Không thể xem hoặc sửa sản phẩm/đơn hàng của Minh Long hay Hoàng Gia.

#### A. Dashboard Chủ Shop (`/seller/dashboard`)
- **Hiển thị:** 4 thẻ KPI (`Đơn mới chờ xử lý`, `Doanh thu tháng`, `Tiền chờ đối soát`, `Sản phẩm chờ Admin duyệt`), biểu đồ doanh thu của Shop, và **Danh sách Thông báo đơn mới (Chuông thông báo)** có nút `Đánh dấu đã đọc` và `Đi tới xử lý đơn`.

#### B. Quản lý Sản phẩm & Upload Ảnh (`/seller/products`, phân trang `10 SP/trang`)
- **Bộ lọc:** Tab trạng thái duyệt (`Tất cả`, `Đang bán - APPROVED`, `Chờ Admin duyệt - PENDING_REVIEW`, `Bị từ chối - REJECTED`, `Tạm ẩn - HIDDEN`), ô tìm theo `SKU` hoặc `Tên sản phẩm`.
- **Các Button & Luồng hoạt động:**
  1. **`+ Thêm sản phẩm mới`** → Mở Form/Modal gồm:
     - **Upload ảnh sản phẩm** (1 ảnh bìa chính + tối đa 4 ảnh phụ; preview ngay trên form; hỗ trợ kéo-thả file `.jpg/.png/.webp` ≤ 5MB).
     - Nhập `Mã SKU` (tự kiểm tra không trùng), `Tên sản phẩm`, `Danh mục`, `Đơn vị tính`, `Mô tả chi tiết`.
     - Nhập `Giá gốc`, **Bảng giá sỉ theo số lượng** (thêm/xóa bậc số lượng), `MOQ tối thiểu`, `Bước nhảy (order_increment)`, `Thuế VAT (8% hoặc 10%)`, `Tồn kho ban đầu` tại kho `WH-HCM`.
     - Bấm **`Gửi duyệt đăng bán`** → Gọi `POST /api/v1/shops/{shopId}/products` → Lưu vào `Products_Catalog` với **`approval_status = "PENDING_REVIEW"`**. Sản phẩm **chưa hiển thị cho Khách** cho đến khi Admin duyệt.
  2. **`Sửa sản phẩm`** → Nếu sửa thông tin quan trọng (giá/ảnh/tên) hoặc sản phẩm bị `REJECTED` (xem rõ lý do Admin từ chối) → cho phép cập nhật và bấm `Gửi duyệt lại`.
  3. **`Ẩn / Hiện sản phẩm`** (với sản phẩm đã được `APPROVED`).
  4. **`Cập nhật Tồn kho nhanh`** → Gọi `PUT /api/v1/shops/{shopId}/inventory/{skuCode}` → Cập nhật ngay số lượng `available_qty`.

#### C. Quản lý Đơn hàng, Giao vận & Xuất Hóa đơn (`/seller/orders`, phân trang `10 đơn/trang`)
- **Bộ lọc:** Tab (`Chờ đóng gói - PACKING`, `Đang vận chuyển - IN_TRANSIT`, `Đã giao - DELIVERED`, `Đã hủy`), tìm theo `Mã đơn` / `Mã vận đơn`.
- **Các Button tuần tự trên từng lô hàng của Shop:**
  1. `Xem chi tiết đơn` (thấy đúng danh sách SKU của Shop mình trong đơn, không lộ hàng của Shop khác).
  2. `Bắt đầu giao hàng` (`PACKING` → `IN_TRANSIT`, nhập mã vận đơn đối tác giao hàng).
  3. **`Xác nhận Đã giao (Deliver)`** (`POST /api/v1/shops/{shopId}/shipments/{shipId}/deliver`):
     - Đổi trạng thái lô hàng → `DELIVERED`.
     - **Tự động sinh Hóa đơn VAT** mang mã `HD-{SHOP}-{YYYY}-{SEQ}` (lưu ở `B2B_Shipments_Invoices` + sinh file hóa đơn).
     - **Tự động tính Hoa hồng sàn (5%–6%) & tạo Bản ghi Đối soát (`Shop_Settlements`)** chuyển sang hàng chờ **Chi trả (Payout)** của Admin.

#### D. Các trang khác của Portal Shop (đều phân trang `10 dòng/trang`)
- **Khuyến mãi Shop (`/seller/vouchers`):** Bấm `+ Tạo Voucher Shop` (mã, giảm %/VNĐ, đơn tối thiểu, lượt dùng, hạn sử dụng) → hiện ngay trên Gian hàng Shop.
- **Đấu thầu RFQ (`/seller/tenders`):** Xem các gói thầu đang mở (`OPEN_BIDDING`) → Bấm `Gửi báo giá cạnh tranh` (đơn giá, bảo hành, ngày giao) → Nhận đơn tự động nếu Buyer trao thầu.
- **Chat & Khiếu nại (`/seller/chat`):** Trả lời tin nhắn khách hàng theo từng hội thoại; xem khiếu nại RMA của đơn hàng Shop và bấm `Gửi giải trình / Đề xuất xử lý` để Admin trọng tài.
- **Đối soát Doanh thu (`/seller/settlements`):** Bảng đối soát theo từng đơn (`Doanh thu gộp`, `Hoa hồng sàn`, `Trừ tranh chấp`, `Thực nhận`, `Trạng thái: Chờ chi trả / Đã chuyển khoản`).

---

### 3.4. Khu vực 3 — Portal Admin Sàn (1 Tài khoản duy nhất: `admin@officehub.vn`)

#### A. Dashboard Toàn sàn (`/admin/dashboard`)
- **Hiển thị:** Tổng GMV toàn sàn, Tổng doanh thu hoa hồng sàn, Số công ty chờ duyệt KYB, **Số Shop mới chờ duyệt**, **Số Sản phẩm chờ kiểm duyệt**, Số tranh chấp RMA đang mở, Tổng tiền đối soát chờ chi trả (mỗi thẻ bấm vào nhảy thẳng tới trang xử lý tương ứng).

#### B. Duyệt Đăng ký Shop mới & Quản lý Shop (`/admin/shops`, phân trang `10 Shop/trang`)
- **Tab lọc:** `Chờ duyệt (PENDING_APPROVAL)`, `Đang hoạt động (ACTIVE)`, `Đang tạm khóa (SUSPENDED)`, `Đã từ chối (REJECTED)`.
- **Các Button:**
  1. `Xem hồ sơ Shop` (xem MST, ảnh GPKD, logo, banner, tài khoản nhận đối soát).
  2. **`Duyệt mở Shop (APPROVE)`** → Đổi `status = "ACTIVE"` → Chủ Shop nhận quyền vào Portal Shop và mở gian hàng trên sàn.
  3. **`Từ chối (REJECT)`** (bắt buộc nhập lý do).
  4. **`Tạm khóa Shop (SUSPEND)`** / **`Mở khóa (ACTIVATE)`** → Tự động gọi `invalidate_products_cache()`: khóa Shop là toàn bộ sản phẩm & voucher của Shop biến mất tức thì khỏi Trang Khách.

#### C. Kiểm duyệt Sản phẩm Shop đăng lên (`/admin/product-approvals`, phân trang `10 SP/trang`)
- **Tab lọc:** `Chờ kiểm duyệt (PENDING_REVIEW)`, `Đã duyệt (APPROVED)`, `Từ chối (REJECTED)`.
- **Giao diện:** Xem ảnh sản phẩm (phóng to kiểm tra), tên Shop, SKU, bảng giá sỉ 4 bậc, MOQ, thuế VAT, mô tả.
- **Các Button:**
  1. **`Duyệt đăng bán (APPROVE)`** → Gọi `PATCH /api/v1/admin/products/{skuCode}/approve` → Đổi `approval_status = "APPROVED"`, xóa cache catalog → Sản phẩm lập tức xuất hiện trên Trang Khách & Gian hàng Shop.
  2. **`Từ chối (REJECT)`** → Nhập lý do (VD: *"Ảnh mờ, sai thuế VAT, giá bất thường"*) → Lưu `rejection_reason` để Chủ Shop thấy và sửa lại.
  3. **`Duyệt hàng loạt`** (checkbox chọn nhiều sản phẩm hợp lệ).

#### D. Duyệt Doanh nghiệp KYB & Cấp hạn mức Net-30 (`/admin/kyb`, phân trang `10 công ty/trang`)
- **Các Button:** `Xem hồ sơ KYB` (MST, ảnh GPKD), **`Duyệt KYB & Cấp hạn mức Net-30`** (`PATCH /api/v1/admin/companies/{id}/credit`), `Điều chỉnh hạn mức công nợ` (chặn giảm thấp hơn công nợ đang khóa).

#### E. Quản lý Đơn hàng, Hóa đơn & Trọng tài Tranh chấp (`/admin/orders`, `/admin/disputes`, `/admin/settlements`)
- **Đơn hàng & Hóa đơn toàn sàn (`/admin/orders`, phân trang `10 đơn/trang`):** Tra cứu mọi đơn theo `Mã đơn`, `Công ty`, `Shop`, `Trạng thái thanh toán VietQR/Ví/Net-30`, xem Hóa đơn VAT và bấm **`Truy vết Saga`** nhảy sang xem log từng bước T0–T5.
- **Trọng tài Tranh chấp (`/admin/disputes`, phân trang `10 phiếu/trang`):** Xem ảnh bằng chứng của Buyer + giải trình của Shop → Bấm **`Chấp nhận hoàn tiền (APPROVE_REFUND)`** (nhập số tiền hoàn ≤ giá trị đơn → cộng thẳng vào **Ví Buyer** & trừ vào **Đối soát Shop**) hoặc **`Từ chối (REJECT)`**.
- **Chi trả Đối soát Shop (`/admin/settlements`, phân trang `10 dòng/trang`):** Bấm **`Xác nhận Chi trả (Payout)`** (`POST /api/v1/admin/settlements/{id}/payout`) → Đổi trạng thái `PAID_OUT` và cập nhật sổ đối soát của Shop.

#### F. Cloud Ops, Saga Trace, Chaos & Athena SQL (`/admin/cloud-ops`)
- **Các Button:** `Bật/Tắt Chaos Fault Injection` (`NONE`, `HOLD_FAIL`, `PAYMENT_FAIL`, `SHIPPING_FAIL`), `Truy vết Saga theo Mã đơn`, `Chạy 4 câu SQL Athena mẫu / SQL tùy biến`, `Reset Dữ liệu Demo`.

---

## 4. Kiến trúc Upload & Lưu trữ Hình ảnh (Local & AWS Cloud)

### 4.1. Những loại hình ảnh hệ thống hỗ trợ upload
| Loại ảnh | Ai upload? | Đường dẫn lưu trữ | Quyền truy cập |
| :--- | :--- | :--- | :--- |
| **Ảnh sản phẩm (bìa + gallery)** | Chủ Shop | `products/{shopId}/{skuCode}/{uuid}.{ext}` | Public (hiển thị trên Trang Khách) |
| **Logo & Banner Shop** | Chủ Shop (khi đăng ký / sửa Shop) | `shops/{shopId}/{logo\|banner}_{uuid}.{ext}` | Public |
| **Banner Flash Sale** | Admin Sàn | `campaigns/{campaignId}/{uuid}.{ext}` | Public |
| **Giấy phép kinh doanh / KYB** | Khách hàng & Chủ Shop mới | `private/kyb/{entityId}/{uuid}.{ext}` | **Private** (chỉ Chủ sở hữu & Admin xem) |
| **Ảnh bằng chứng khiếu nại RMA** | Khách hàng / Chủ Shop | `private/disputes/{ticketId}/{uuid}.{ext}` | **Private** (Buyer, Shop liên quan & Admin) |

### 4.2. Cách thức hoạt động Dual-Mode (Local ↔ AWS)
- **Kiểm tra hợp lệ (Validation):** Chỉ chấp nhận `.jpg`, `.jpeg`, `.png`, `.webp`; dung lượng tối đa **5 MB / ảnh**; đổi tên thành UUID để tránh trùng và chống path traversal.
- **Chế độ Local (`APP_ENV=local`):**
  1. Frontend gửi `multipart/form-data` lên `POST /api/v1/uploads/image?category=products&ownerId=SHOP-ANPHAT`.
  2. Backend lưu file vật lý vào `backend/static/uploads/{category}/{ownerId}/{uuid}.{ext}`.
  3. FastAPI mount `StaticFiles(directory="backend/static", name="static")` tại `/static` (và `vite.config.ts` proxy `/static` → `http://localhost:8000`).
  4. Backend trả `{ "url": "/static/uploads/products/SHOP-ANPHAT/abc123.webp" }` để lưu vào trường `image_url` của `Products_Catalog`.
- **Chế độ AWS Cloud (`APP_ENV=aws`):**
  1. Frontend gọi `POST /api/v1/uploads/presigned-url` với `{ category, fileName, contentType }`.
  2. Lambda tạo **Amazon S3 Presigned PUT URL** (hết hạn 5 phút) trỏ vào bucket `oh-{stage}-media-bucket`.
  3. Frontend `PUT` thẳng file ảnh lên S3 (không đi qua Lambda, tránh giới hạn payload 6MB của API Gateway).
  4. Ảnh public được phân phối siêu nhanh qua **Amazon CloudFront CDN** (`https://{cdnDomain}/products/...`); ảnh private (GPKD/KYB) chỉ xem được qua **Presigned GET URL** có hạn 5 phút.

---

## 5. Công thức Tính tiền, Thanh toán VietQR & Lưu trữ Hóa đơn / Mã đơn / Mã sản phẩm

### 5.1. Công thức Tính tiền chi tiết (4 tầng giá + VAT + Voucher)
1. **Xác định đơn giá (`unitPrice`) theo 4 tầng ưu tiên:**
   - **Tầng 1:** Giá báo giá RFQ riêng (`RFQ_Quotes`, nếu `status=ACCEPTED` và còn hạn).
   - **Tầng 2:** Giá hợp đồng B2B riêng (`Contract_Prices`, nếu `status=ACTIVE` và còn hạn).
   - **Tầng 3:** Giá sỉ theo bậc số lượng (`Products_Catalog.tiered_prices` theo `qty`).
   - **Tầng 4:** Giá niêm yết gốc (`Products_Catalog.base_price`).
2. **Tính từng dòng sản phẩm:**
   - `lineSubtotal = unitPrice × qty`
   - `lineVat = round(lineSubtotal × vatRate)` *(VAT 8% hoặc 10% theo từng SKU)*
   - `lineTotal = lineSubtotal + lineVat`
3. **Gom theo từng Shop (`shopGroups`):**
   - `shopSubtotal`, `shopVat`, `shopTotal = shopSubtotal + shopVat`.
4. **Áp dụng Voucher (Contract C1):**
   - Giảm giá Voucher từng Shop (`Shop_Vouchers`) → Giảm giá Voucher toàn sàn (`Platform_Vouchers`, áp trần `max_discount_amount`).
   - `voucherDiscount = shopDiscountTotal + platformDiscountTotal`.
5. **Tổng thanh toán cuối cùng:**
   - `grandTotal = max(0, subtotal + vatAmount - voucherDiscount)`.

### 5.2. Cấu hình Thanh toán Chuyển khoản VietQR (Thông tin tài khoản thật)
Cập nhật thống nhất trong `backend/database/seed_person_a.py` và `backend/common/vietqr.py`:
- **Ngân hàng:** Ngân hàng TMCP Ngoại thương Việt Nam — **Vietcombank** (`bankId: "vietcombank"`, mã BIN `970436`)
- **Số tài khoản:** `9344566957`
- **Tên chủ tài khoản:** `TRAN THANH LUON`
- **Template QR:** `compact2`
- **Định dạng URL tạo ảnh QR động:**
  ```text
  https://img.vietqr.io/image/vietcombank-9344566957-compact2.png?amount={grandTotal}&addInfo={orderId}&accountName=TRAN%20THANH%20LUON
  ```
- **Nội dung chuyển khoản bắt buộc:** Mã đơn hàng `orderId` (VD: `O-20261215-8F3A`) để hệ thống đối chiếu tự động 1-1 với đơn hàng.
- **Vòng đời giao dịch VietQR:**
  - `T3` tạo bản ghi trong `Payment_Transactions` (`status="AWAITING_TRANSFER"`, `expires_at = now + 900s`).
  - Khách quét QR chuyển khoản vào `Vietcombank - 9344566957 - TRAN THANH LUON` → Bấm `Tôi đã chuyển khoản` (hoặc Webhook ngân hàng gọi `POST /api/v1/webhooks/payment` với `{ orderId, gatewayRef, status: "PAID" }`).
  - `Payment_Transactions.status` → `"PAID"`, lưu `paid_at` & `gateway_ref` → Saga tiếp tục `T4 → T5`.

### 5.3. Nơi lưu trữ Hóa đơn, Mã đơn, Mã sản phẩm & Quy ước sinh Mã

| Thực thể | Quy ước Mã | Bảng lưu trữ (Local SQLite & AWS DynamoDB) | Khóa chính (PK / SK) & Trường quan trọng |
| :--- | :--- | :--- | :--- |
| **Mã sản phẩm** | `A4-DD70`, `INK-CAN325`, `CHR-ERGO01` (hoặc mã Shop tự đặt) | `Products_Catalog` | `PK = PROD#{sku_code}`, `SK = META`<br>Lưu: `product_id`, `sku_code`, `shop_id`, `image_url`, `gallery_urls`, `base_price`, `tiered_prices`, `moq`, `order_increment`, `vat_rate`, `approval_status` (`PENDING_REVIEW`/`APPROVED`/`REJECTED`). |
| **Tồn kho theo Kho** | Theo `shop_id` + `sku_code` + `warehouse_id` | `Inventory_Stock` | `PK = SKU#{shop_id}#{sku_code}`, `SK = WAREHOUSE#{wh}`<br>Lưu: `available_qty`, `locked_qty`, `version` (Optimistic Lock). |
| **Mã đơn hàng tổng** | `O-YYYYMMDD-XXXX` (hoặc `O-TND-...` từ RFQ) | `B2B_Orders` | `PK = ORDER#{order_id}`, `SK = META`<br>Lưu: `order_id`, `company_id`, `user_id`, `shop_ids`, `subtotal`, `vat_amount`, `voucher_discount`, `grand_total`, `payment_method`, `order_status`, `saga_id`, `created_at`. |
| **Chi tiết Sản phẩm trong Đơn** | Từng SKU trong đơn hàng | `B2B_Order_Items` | `PK = ORDER#{order_id}`, `SK = ITEM#{shop_id}#{sku_code}`<br>Lưu **snapshot** lúc mua (`sku_code`, `product_name`, `image_url`, `qty`, `unit_price`, `vat_rate`, `line_subtotal`, `line_total`) để sau này Shop đổi giá vẫn giữ đúng hóa đơn cũ. |
| **Giao dịch Thanh toán & Biên lai VietQR** | `TXN-{order_id}` | `Payment_Transactions` | `PK = ORDER#{order_id}`, `SK = TXN#TXN-{order_id}`<br>Lưu: `payment_method`, `amount`, `bank_id: "vietcombank"`, `account_no: "9344566957"`, `account_name: "TRAN THANH LUON"`, `transfer_content: order_id`, `qr_url`, `gateway_ref`, `status`, `paid_at`. |
| **Vận đơn & Hóa đơn VAT (theo từng Shop)** | Vận đơn: `SHP-{SHOP}-{SEQ}`<br>Hóa đơn VAT: `HD-{SHOP}-{YYYY}-{SEQ}` | `B2B_Shipments_Invoices` *(+ File PDF lưu ở `backend/static/invoices/` hoặc AWS S3 `s3://oh-{stage}-datalake/invoices/`)* | `PK = ORDER#{order_id}`, `SK = SHIP#{shop_id}`<br>Lưu: `shipment_id`, `invoice_number`, `invoice_pdf_url`, `shop_id`, `company_id`, `subtotal`, `vat_amount`, `total_amount`, `status`, `delivered_at`. |
| **Đối soát Chi trả Shop** | `STL-{SHOP}-{order_id}` | `Shop_Settlements` | `PK = SHOP#{shop_id}`, `SK = SETTLE#{order_id}`<br>Lưu: `invoice_number`, `gross_amount`, `commission_rate`, `commission_amount`, `dispute_deduction`, `net_payout`, `status` (`PENDING_PAYOUT` / `PAID_OUT`), `version`. |
| **Lịch sử đối chiếu Saga** | `SAGA-{order_id}` | `Saga_Execution_Logs` | `PK = SAGA#{order_id}`, `SK = STEP#{seq}`<br>Lưu: `step_name` (`T0`–`T5`, `C3`–`C1`), `status`, `detail`, `timestamp`. |

---

## 6. Sáu Luồng Hoạt động Liên kết Chéo (End-to-End Flows)

1. **Luồng 1 — Đăng ký Shop mới → Admin Duyệt Shop → Shop đăng Sản phẩm kèm ảnh → Admin Duyệt Sản phẩm → Khách thấy trên sàn:**
   - Người bán đăng ký tại `/register-shop` (`PENDING_APPROVAL`) → Admin vào `/admin/shops` bấm `Duyệt mở Shop` (`ACTIVE`) → Chủ Shop đăng nhập Portal Shop, vào `/seller/products` upload ảnh & tạo SKU mới (`PENDING_REVIEW`) → Admin vào `/admin/product-approvals` xem ảnh & bấm `Duyệt đăng bán` (`APPROVED`, xóa cache) → Sản phẩm hiện ngay trên Trang Khách `/`.
2. **Luồng 2 — Khách vãng lai → Bấm thêm giỏ → Popup Đăng nhập → Giỏ hàng → Thanh toán VietQR (`9344566957` - `TRAN THANH LUON`) → Shop giao hàng & Xuất Hóa đơn VAT → Admin Payout:**
   - Guest lướt 3 Shop → bấm `Thêm vào giỏ` → bật Popup Login → đăng nhập xong tự thêm vào giỏ → vào `/cart` chỉnh số lượng theo MOQ, áp Voucher → sang `/checkout` chọn **VietQR** → quét mã Vietcombank `9344566957` (`TRAN THANH LUON`) → xác nhận thanh toán → Saga `T4→T5` tách đơn cho từng Shop + bắn **Chuông thông báo Portal Shop** + bắn EventBridge C3 cộng điểm Loyalty & đẩy doanh thu sang Athena → Chủ Shop bấm `Đóng gói` → `Đang giao` → `Đã giao` (tự xuất Hóa đơn VAT `HD-...` + tạo `Shop_Settlements`) → Admin bấm `Chi trả (Payout)`.
3. **Luồng 3 — Đăng ký Khách hàng B2B mới → Chờ KYB → Admin Duyệt KYB & Cấp Net-30 → Mở khóa Đấu thầu & Công nợ:**
   - Khách đăng ký tại `/register` (`PENDING_KYB`) → mua được VietQR nhưng bị chặn Net-30 & RFQ → Admin vào `/admin/kyb` bấm `Duyệt KYB & Cấp hạn mức 50tr` → Khách hàng F5 thấy trạng thái `VERIFIED` và đặt đơn Net-30 / tạo gói thầu RFQ được ngay.
4. **Luồng 4 — Nhân viên đặt vượt hạn mức → Gửi duyệt PR → Trưởng phòng Duyệt PR → Tự động chạy Saga Checkout:**
   - `REQUESTER` đặt đơn > 5tr → nút đổi thành `Gửi duyệt PR` → `APPROVER` vào `/purchase-requests` bấm `Phê duyệt` → kích hoạt Saga `T0→T5` và báo đơn mới sang Portal Shop.
5. **Luồng 5 — Đấu thầu ngược RFQ (Buyer ↔ 3 Shop):**
   - Buyer tạo gói thầu ở `/tenders` → 3 Shop vào `/seller/tenders` gửi báo giá cạnh tranh → Buyer xem bảng xếp hạng, bấm `Trao thầu` → tự động sinh đơn hàng cho Shop thắng thầu.
6. **Luồng 6 — Khiếu nại RMA → Shop giải trình → Admin Trọng tài Hoàn tiền Ví & Trừ Đối soát Shop + Chaos Test:**
   - Buyer mở khiếu nại kèm ảnh lỗi → Shop giải trình → Admin duyệt hoàn tiền → tiền cộng ngay vào `Customer_Wallets` của Buyer và trừ vào `Shop_Settlements` của Shop. Admin bật Chaos `PAYMENT_FAIL` → đơn mới của Buyer tự động rollback `C2→C1` trả tồn kho về nguyên trạng.

---

## 7. Phân tách rạch ròi: Thương mại điện tử (E-Commerce) vs Điện toán đám mây (Cloud Computing / AWS)

| Nhóm chức năng | Phần thuộc Thương mại điện tử (E-Commerce) | Phần thuộc Điện toán đám mây (Cloud Computing / AWS) |
| :--- | :--- | :--- |
| **1. Đăng ký, Phân quyền & Kiểm duyệt** | - Đăng ký tài khoản Khách B2B, đăng ký mở Shop mới.<br>- Quy trình Admin duyệt KYB doanh nghiệp, duyệt Shop mới, kiểm duyệt sản phẩm trước khi lên kệ.<br>- Phê duyệt nội bộ PR theo hạn mức công ty. | - **Amazon Cognito** (User Pool, JWT Auth, RBAC theo Group `ADMIN`/`SHOP`/`BUYER`).<br>- **AWS IAM** phân quyền tối thiểu (Least Privilege) giữa các Lambda.<br>- **AWS KMS** mã hóa dữ liệu ví, công nợ, hóa đơn & **AWS WAFv2** bảo vệ API khỏi bot/DDoS. |
| **2. Gian hàng, Hình ảnh & Định giá B2B** | - Trang Khách xem 3 Shop & sản phẩm, phân trang 12 SP/trang, chi tiết sản phẩm, ảnh gallery.<br>- Chính sách B2B: MOQ, bước nhảy số lượng, giá sỉ 4 bậc, giá hợp đồng, thuế VAT, Voucher tầng Shop + tầng Sàn. | - **Amazon S3 + Presigned URL + CloudFront CDN** lưu trữ & phân phối ảnh sản phẩm/logo/banner và ảnh GPKD riêng tư.<br>- **Amazon DynamoDB** (`PAY_PER_REQUEST`, Single/Multi-table PK/SK, GSI) lưu trữ mở rộng không giới hạn.<br>- **Amazon ElastiCache (Redis)** cache danh mục (`< 2ms`) & tự động invalidate khi Admin duyệt SP/khóa Shop. |
| **3. Flash Sale & Xử lý tải cao** | - Chương trình Flash Sale số lượng giới hạn (10 suất giá sốc), đồng hồ đếm ngược, chặn mua vượt quỹ. | - **Redis Lua Script Atomic Decrement** chống bán âm kho (`0 oversell`) dưới tải 100+ kết nối đồng thời (kiểm chứng bằng k6 & Python load test). |
| **4. Giỏ hàng Đa Shop, VietQR & Đơn hàng** | - Tách đơn hàng tự động theo từng Shop trong 1 lần checkout.<br>- Chuyển khoản **VietQR Vietcombank (`9344566957` — `TRAN THANH LUON`)**, Ví nội bộ, Công nợ Net-30.<br>- Quản lý giao vận, xuất **Hóa đơn VAT** & đối soát hoa hồng sàn 5–6%. | - **AWS Step Functions (Saga Pattern T0→T5 & C3→C1)** điều phối giao dịch phân tán đa dịch vụ.<br>- **DynamoDB `TransactWriteItems` + Optimistic Locking (`version`) + Idempotency TTL** chống trừ kho/trừ tiền trùng.<br>- **Amazon SQS Dead-Letter Queue (DLQ)** xử lý lỗi bù trừ (`MANUAL_RECOVERY_REQUIRED`). |
| **5. Hậu mãi, Đấu thầu RFQ & Thông báo** | - Đấu thầu ngược B2B, Chat 2 chiều Buyer–Shop, Đánh giá sản phẩm 1–5 sao, Khiếu nại RMA & Trọng tài hoàn tiền tức thì vào Ví. | - **Amazon EventBridge (`OfficeHubEventBus`)** kiến trúc hướng sự kiện (Event-Driven) nối đơn `CONFIRMED` sang cộng điểm Loyalty, ghi CDP & báo cáo.<br>- **Amazon SNS** gửi cảnh báo & thông báo tự động. |
| **6. Phân tích Dữ liệu, AI & Vận hành** | - Tìm kiếm ngữ nghĩa tiếng Việt, Gợi ý sản phẩm mua kèm, Trợ lý AI lập đơn theo ngân sách công ty, Báo cáo doanh thu đa Shop. | - **Amazon S3 Data Lake + AWS Glue + Amazon Athena** truy vấn SQL phân tích trên dữ liệu Parquet (TTL 90 ngày).<br>- **AWS CloudWatch Dashboard/Alarms**, **AWS SAM IaC (`template.yaml`)** & **Chaos Engineering (`FAULT_INJECT`)**. |

---

## 8. Lộ trình Triển khai Đề xuất (6 Giai đoạn — làm tuần tự không bỏ sót)

1. **Giai đoạn N1 — Nền tảng Auth, Seed Ảnh, VietQR chuẩn & Dọn cấu hình cổng:**
   - Thêm API `backend/api/auth.py` (`/login`, `/register`, `/register-shop`, `/me`, `/change-password`) + JWT/session + password hash.
   - Cập nhật VietQR sang `Vietcombank - 9344566957 - TRAN THANH LUON`.
   - Thêm `image_url`, `gallery_urls`, `logo_url`, `banner_url`, `approval_status`, `shipping_addresses`, `invoice_info` vào Seed & Schema, tạo bộ ảnh thật trong `backend/static/uploads/`.
   - Xóa file `frontend/vite.config.js` thừa để cố định 1 cổng duy nhất `http://localhost:3000`.
2. **Giai đoạn N2 — API Upload Ảnh, Phân trang, Tài chính khép kín & Kiểm duyệt Shop/Sản phẩm:**
   - Tạo `backend/api/uploads.py` (Local `StaticFiles` + AWS S3 Presigned URL).
   - Bổ sung phân trang chuẩn (`page`, `pageSize`, `totalItems`, `totalPages`) cho các endpoint danh sách.
   - Thêm API duyệt Shop mới (`PENDING_APPROVAL` → `ACTIVE`/`REJECTED`), duyệt Sản phẩm (`PENDING_REVIEW` → `APPROVED`/`REJECTED`), cấu hình hồ sơ Shop (`/shops/{shopId}/profile`), Sổ địa chỉ & Thông tin VAT (`/profile`), **Nạp tiền Ví (`POST /wallet/topup`)**, **Trả công nợ Net-30 (`POST /wallet/repay-credit`)**, **Khách hàng Hủy đơn (`POST /orders/{orderId}/cancel` chạy Saga `C3→C2→C1`)**, và **Chuông thông báo Buyer (`GET/PATCH /notifications`)**.
3. **Giai đoạn N3 — Design System UI, Trang Khách (Guest), Login/Register, ProtectedRoute & Footer:**
   - Tạo bộ component dùng chung `frontend/src/components/ui/` (`Button`, `ProductCard`, `ShopCard`, `PaginationBar`, `StatusBadge`, `ImageUploader`, `LoginModal`, `ConfirmReasonModal`, `EmptyState`, `SkeletonLoader`, `Footer`, `ProtectedRoute`).
   - Xây dựng Trang Khách `/` (xem 3 Shop, sản phẩm có ảnh thật, phân trang 12 SP/trang, chi tiết SP) + **Popup Đăng nhập khi bấm Thêm vào giỏ**.
   - Xây dựng `/login`, `/register`, `/register-shop` và phân luồng tự động theo Role (chặn truy cập chéo URL qua `ProtectedRoute`).
4. **Giai đoạn N4 — Portal Khách hàng B2B (Khép kín Giỏ hàng → VietQR → Đơn hàng, Hóa đơn & Ví/Công nợ):**
   - Hoàn thiện `/cart` (MOQ, xóa, áp voucher, tính tiền realtime), `/checkout` (chọn địa chỉ từ Sổ địa chỉ, QR Vietcombank `9344566957` — `TRAN THANH LUON`, nút xác nhận chuyển khoản).
   - Hoàn thiện `/orders` (lịch sử đơn, **nút Hủy đơn**, **Xem & In/Tải Hóa đơn VAT**, đánh giá, khiếu nại), `/wallet` (**Nạp tiền Ví**, **Trả nợ Net-30**), `/profile` (Sổ địa chỉ, thông tin VAT, đổi mật khẩu), và **Chuông thông báo Buyer**.
5. **Giai đoạn N5 — Portal 3 Chủ Shop (Cách ly theo `shop_id`):**
   - Xây dựng Sidebar riêng cho Shop: Dashboard + Chuông đơn mới, Quản lý Sản phẩm (form upload ảnh + gửi duyệt), Cập nhật tồn kho, Xử lý đơn & bấm `Deliver` xuất hóa đơn, **Cấu hình Gian hàng (`/seller/profile`)**, **Xuất CSV** đơn hàng/đối soát, Voucher, Đấu thầu, Chat & Đối soát.
6. **Giai đoạn N6 — Portal Admin Sàn & Kiểm thử Liên thông Toàn hệ thống:**
   - Hoàn thiện Sidebar Admin: Dashboard tổng quan, Duyệt Shop mới, Kiểm duyệt Sản phẩm, Duyệt KYB, Quản lý Đơn/Hóa đơn, Trọng tài Tranh chấp, Payout Đối soát (**kèm Xuất CSV**), Cloud Ops.
   - Chạy kiểm thử toàn bộ 6 luồng liên kết chéo + cập nhật `aws/template.yaml` (thêm S3 Media Bucket + CloudFront).

---

## 9. Frontend — Hệ thống Thiết kế Giao diện (Design System chuẩn Shopee × Lazada cho OfficeHub B2B)

Để toàn bộ các trang (**Trang Khách, Portal Khách hàng, Portal 3 Shop, Portal Admin**) nhìn chuyên nghiệp, đồng bộ như một sàn thương mại điện tử lớn thực thụ và khớp 100% với toàn bộ luồng ở Mục 1–8, giao diện Frontend được chuẩn hóa theo phong cách **Hybrid Shopee × Lazada Mall (B2B Enterprise)**.

### 9.1. Học hỏi từ Shopee & Lazada và Ứng dụng vào OfficeHub B2B

| Yếu tố giao diện | Chuẩn Shopee | Chuẩn Lazada / LazMall | Ứng dụng đồng bộ cho OfficeHub B2B |
| :--- | :--- | :--- | :--- |
| **Tông màu chủ đạo** | Cam đỏ năng lượng (`#EE4D2D`), nền xám sáng (`#F5F5F5`), card trắng phẳng. | Xanh Navy uy tín (`#0F146D`), nhấn cam/hồng cho khuyến mãi, nhấn mạnh gian hàng Mall. | **Cam thương hiệu (`#EA580C` / `orange-600`)** cho mua sắm & CTA + **Xanh Navy (`#0F172A` / `slate-900`)** cho tính doanh nghiệp B2B, Sidebar Admin & huy hiệu `Official Shop`. |
| **Header & Tìm kiếm** | Header 2 tầng: thanh tiện ích mỏng phía trên + thanh chính có **ô Search rộng 55%** và icon Giỏ hàng badge đỏ. | Có danh mục xổ xuống + thanh tìm kiếm lớn + nút Chăm sóc khách hàng / Kênh người bán rõ ràng. | **Header 2 tầng cố định (Sticky)** cho Guest & Buyer: Tầng 1 (`Kênh Người Bán`, `Mở Shop`, `Đăng nhập / Đăng ký`), Tầng 2 (`Logo`, `Ô tìm kiếm + nút AI Search`, `Ví B2B`, `Giỏ hàng badge đỏ`). |
| **Card Sản phẩm** | Ảnh vuông `1:1`, tag góc trái (`Mall`/`Yêu thích`), tag góc phải (`-15%`), tên tối đa 2 dòng, giá cam đậm, dòng `Đã bán`. | Ảnh sạch, hiện rõ giá gốc gạch ngang, voucher tag nhỏ, đánh giá sao + khu vực kho. | Ảnh vuông `1:1` có hiệu ứng hover nhẹ + badge `Tên Shop` + tag `Flash Sale / Giá sỉ` + tên `line-clamp-2` + giá cam đậm + **nhãn `MOQ ≥ X`** + nút `Thêm giỏ` gọn ở chân card. |
| **Nút CTA mua hàng** | Cặp 2 nút cạnh nhau cực dễ nhận diện: **`Thêm Vào Giỏ Hàng`** (nền cam nhạt, viền cam) + **`Mua Ngay`** (nền cam đặc). | Nút `Mua Ngay` + `Thêm vào giỏ hàng` kích thước lớn (`48px`), nổi bật nhất màn hình. | Áp dụng đúng cặp nút chuẩn Shopee tại Trang Chi tiết SP (`44px–48px`), chưa login bấm vào tự bật **Login Popup**. |
| **Cổng Người bán / Admin** | **Shopee Seller Centre**: Sidebar trái cố định, nhóm mục rõ ràng, bảng đơn có tab trạng thái + nút thao tác từng bước. | **Lazada Seller Center**: Card KPI ở đầu trang, bộ lọc theo mã đơn/SKU, nút hành động chính góc trên bên phải. | Tách hẳn **Seller Layout** (Sidebar trắng viền cam) và **Admin Layout** (Sidebar Navy `slate-900`) có badge số lượng chờ duyệt (`Chờ duyệt (3)`). |

---

### 9.2. Bảng Màu (Color Tokens) & Typography Thống nhất (Tailwind CSS)

| Vai trò màu | Mã Hex | Tailwind Class | Quy tắc sử dụng bắt buộc |
| :--- | :--- | :--- | :--- |
| **Primary (Thương hiệu & CTA)** | `#EA580C` | `bg-orange-600`, `text-orange-600` | Nút chính (`Mua ngay`, `Đặt hàng`, `Đăng nhập`, `+ Thêm sản phẩm`), giá bán, tab đang chọn. |
| **Primary Hover** | `#C2410C` | `hover:bg-orange-700` | Trạng thái di chuột trên nút Primary. |
| **Primary Soft (Nền nhấn nhẹ)** | `#FFF7ED` | `bg-orange-50`, `border-orange-200` | Nút `Thêm vào giỏ hàng`, khung Flash Sale, dòng đang chọn. |
| **Enterprise Navy (B2B/Admin)** | `#0F172A` | `bg-slate-900`, `text-slate-900` | Thanh Top Utility Bar, Sidebar Portal Admin, tiêu đề chính, huy hiệu `Official Shop`. |
| **Page Background** | `#F5F5F7` | `bg-slate-50` | Nền toàn trang để các khung card trắng nổi bật rõ ràng (chuẩn Shopee/Lazada). |
| **Surface / Card** | `#FFFFFF` | `bg-white`, `border-slate-200` | Khung sản phẩm, khung shop, bảng dữ liệu, modal, form. |
| **Success / Verified / Approved** | `#059669` | `bg-emerald-600`, `bg-emerald-50` | Trạng thái `VERIFIED`, `APPROVED`, `CONFIRMED`, `DELIVERED`, `PAID_OUT`, nút `Duyệt`. |
| **Warning / Pending** | `#D97706` | `bg-amber-500`, `bg-amber-50` | Trạng thái `PENDING_KYB`, `PENDING_REVIEW`, `PENDING_APPROVAL`, `AWAITING_TRANSFER`. |
| **Danger / Error / Reject** | `#E11D48` | `bg-rose-600`, `bg-rose-50` | Trạng thái `SUSPENDED`, `REJECTED`, `CANCELLED`, nút `Từ chối`, `Khóa Shop`, `Xóa`, cảnh báo MOQ. |
| **Info / VietQR / Cloud** | `#2563EB` | `bg-blue-600`, `bg-blue-50` | Khung thanh toán **VietQR Vietcombank**, badge `AWS Serverless`, nút `Truy vết Saga`. |

- **Typography:** Font `Inter` (hỗ trợ tiếng Việt chuẩn, đã khai báo trong `index.css`). Mọi số tiền (`VNĐ`), mã đơn, số lượng tồn kho bắt buộc dùng `tabular-nums` để căn thẳng hàng khi đặt trong bảng.

---

### 9.3. Bố cục & Sắp xếp Button chi tiết trên từng Loại Trang

#### 1. Header Trang Khách & Portal Buyer (2 tầng chuẩn Shopee)
- **Tầng 1 — Top Bar (`h-8`, `bg-slate-900 text-slate-200 text-xs`):**
  - *Bên trái:* `Kênh Người Bán` (nếu đã login Shop) | `Mở Shop trên OfficeHub` (`/register-shop`) | `Hỗ trợ B2B`
  - *Bên phải:*
    - Khi **Chưa đăng nhập (Guest):** `Đăng ký` | `Đăng nhập`
    - Khi **Đã đăng nhập (Buyer):** `Badge KYB (VERIFIED/PENDING)` | `Tên Công ty & Vai trò` | `Đơn hàng của tôi` | `Đăng xuất`
- **Tầng 2 — Main Header (`h-18`, `bg-white border-b sticky top-0 z-30`):**
  - *Trái:* Logo `OH OfficeHub B2B` (bấm về `/`).
  - *Giữa (chiếm 50–55% chiều rộng):* Thanh tìm kiếm viền cam `border-2 border-orange-600 rounded-lg` có nút `Tìm kiếm` nền cam ở cuối + nút icon tia sét `AI Copilot` ngay cạnh.
  - *Phải:* Nút `Ví B2B` (khi đã login) + **Icon Giỏ hàng lớn có badge đỏ góc trên phải** (bấm vào mở `/cart`, nếu Guest bấm vào bật Login Popup).
- **Tầng 3 — Sub-Nav Buyer (chỉ hiện khi Buyer đã đăng nhập):** Các link gọn 1 hàng: `Trang chủ & Flash Sale`, `Danh mục B2B`, `3 Gian hàng Shop`, `Duyệt PR`, `Ví & Voucher`, `Đấu thầu RFQ`, `Hậu mãi`.

#### 2. Trang Chủ & Danh mục Sản phẩm (`/`, `/catalog`, `/shops/:shopId`)
- **Khối Hero (Trang chủ `/`):** Banner chính lớn (cột 8/12) + 2 banner khuyến mãi nhỏ bên phải (cột 4/12, gồm 1 banner *Đăng ký mở Shop* và 1 banner *Trợ lý AI mua sắm B2B*).
- **Khối Flash Sale:** Header nền cam chuyển sắc (`from-orange-600 to-rose-600`), chữ `FLASH SALE` + đồng hồ đếm ngược `00 : 14 : 59` + dải card có thanh tiến độ `Còn X/10 suất` + nút `Săn ngay` màu cam.
- **Khối 3 Shop Chính hãng (Official Shops):** 3 thẻ bằng nhau (`grid-cols-1 md:grid-cols-3 gap-4`), mỗi thẻ có ảnh Banner nhỏ, Logo tròn nổi ở góc, Tên Shop, ngành hàng, số sản phẩm, nút `Xem Gian Hàng →`.
- **Khối Lưới Sản phẩm (`12 SP/trang`):**
  - Thanh bộ lọc ngang phía trên (giống Shopee): `Sắp xếp theo: [Phổ biến] [Mới nhất] [Giá tăng dần] [Giá giảm dần]` + Lọc theo Shop (`Tất cả`, `An Phát`, `Minh Long`, `Hoàng Gia`) + Lọc theo Danh mục.
  - Lưới `4 cột` trên Desktop (`2 cột` trên Mobile).
  - Dưới cùng là **Thanh Phân trang chuẩn (`PaginationBar`)** căn giữa: `[< Trước] [1] [2] [3] [Sau >]` + dòng `Hiển thị 1–12 / 36 sản phẩm`.

#### 3. Trang Chi tiết Sản phẩm (`/products/:sku` — Layout 2 cột 5:7 chuẩn Shopee)
- **Cột trái (5/12):** Khung ảnh chính vuông `1:1` (`rounded-xl border`) + hàng ảnh phụ (`thumbnail`) bấm để đổi ảnh lớn.
- **Cột phải (7/12):**
  1. Dòng trên: Huy hiệu `Official Shop` + Tên Shop + Link `Xem Shop`.
  2. Tên sản phẩm (`text-2xl font-bold`) + Mã `SKU` + Đánh giá sao + Tồn kho (`Còn 120 hộp`).
  3. **Khung Giá sỉ 4 bậc (`bg-orange-50/70 rounded-xl p-4`):** Hiển thị nổi bật giá hiện tại theo số lượng đang chọn (`text-3xl font-bold text-orange-600`) và bảng mini các mốc giảm giá (VD: `≥ 20: 90.000đ`, `≥ 50: 85.000đ`).
  4. Dòng thông số B2B: `MOQ tối thiểu`, `Bước nhảy`, `Thuế VAT`, `Kho giao hàng`.
  5. **Hàng chọn số lượng:** `[-]` `[ input số lượng ]` `[+]` (tự khóa nút `-` khi bằng MOQ).
  6. **Hàng nút CTA (quan trọng nhất — đặt ngang hàng, chiều cao `48px`):**
     - Nút 1 (Secondary): **`Thêm Vào Giỏ Hàng`** (`bg-orange-50 border-2 border-orange-600 text-orange-600 hover:bg-orange-100`).
     - Nút 2 (Primary): **`Mua Ngay`** (`bg-orange-600 text-white hover:bg-orange-700 shadow-sm`).
     - Nút 3 (Icon/Outline): **`Chat với Shop`** (`border border-slate-300 text-slate-700 hover:bg-slate-50`).

#### 4. Trang Giỏ hàng (`/cart`) & Thanh toán VietQR (`/checkout`)
- **Trang Giỏ hàng (`/cart`):**
  - Bố cục 2 cột (`8/12` danh sách món gom theo từng Shop + `4/12` khung Tổng kết tiền bám dính `sticky top-24`).
  - Trong từng dòng sản phẩm: Ảnh nhỏ `64×64`, Tên + SKU, Đơn giá (có tag tầng giá), Bộ chỉnh `[-][qty][+]`, Thành tiền cam đậm, và nút `Xóa` dạng icon thùng rác (`text-slate-400 hover:text-rose-600`) ở ngoài cùng bên phải.
  - Khung Tổng kết bên phải: Ô chọn Voucher Shop/Sàn → Dòng `Tạm tính`, `VAT`, `Giảm Voucher`, kẻ ngang → **`Tổng thanh toán` (`text-2xl font-bold text-orange-600`)** → 1 nút CTA to rộng toàn khung (`w-full py-3.5 bg-orange-600`): `Tiến hành Thanh toán` (hoặc `Gửi duyệt PR` nếu vượt hạn mức).
- **Trang Thanh toán (`/checkout`):**
  - 3 thẻ chọn Phương thức thanh toán dạng Radio Card lớn có icon rõ ràng (`VietQR Vietcombank`, `Ví OfficeHub`, `Công nợ Net-30`).
  - Khi chọn **VietQR** và bấm `Đặt hàng`: Mở khung **Thanh toán VietQR nổi bật** (viền xanh `border-blue-200 bg-blue-50/40`): Trái hiển thị **ảnh mã QR Vietcombank `9344566957` — `TRAN THANH LUON`**, Phải hiển thị bảng thông tin chuyển khoản kèm nút `Copy` từng dòng, đồng hồ đếm ngược 15 phút, nút chính xanh lá **`Tôi đã chuyển khoản (Xác nhận)`** và nút phụ **`Hủy giao dịch`**.

#### 5. Layout Portal Chủ Shop (`/seller/*`) & Portal Admin (`/admin/*`)
- **Bố cục Dashboard chuẩn Shopee Seller Centre:**
  - **Sidebar trái cố định (`w-64 shrink-0`):**
    - Portal Shop: Nền trắng (`bg-white border-r`), Logo Shop ở trên, mục đang chọn tô `bg-orange-50 text-orange-700 border-r-4 border-orange-600`.
    - Portal Admin: Nền Navy (`bg-slate-900 text-slate-300`), mục đang chọn tô `bg-orange-600 text-white`.
  - **Khu vực nội dung chính (`flex-1 bg-slate-50 p-6`):**
    - Thanh tiêu đề trang: Trái là Tiêu đề + mô tả ngắn; Phải là **Nút hành động chính** (VD: `+ Thêm sản phẩm mới`, `+ Tạo Voucher`).
    - Hàng KPI Cards (`grid-cols-4 gap-4`).
    - Khung bảng dữ liệu trắng (`bg-white rounded-xl border border-slate-200`):
      - Hàng trên cùng: Tab lọc trạng thái (có badge số lượng) + Ô tìm kiếm.
      - Bảng dữ liệu chuẩn (`10 dòng/trang`): cột hành động ngoài cùng bên phải thống nhất thứ tự nút: **`[Xem]` (xám) → `[Duyệt / Xác nhận]` (xanh lá) → `[Từ chối / Khóa]` (viền đỏ)**.
      - Hàng dưới cùng: Thanh `PaginationBar` (`10 / 20 / 50 dòng/trang`).

---

### 9.4. Bộ Component Dùng Chung (`frontend/src/components/ui/`) để đảm bảo Đồng bộ 100%

Toàn bộ 4 khu vực bắt buộc tái sử dụng chung 1 bộ component nền tảng (không tự viết style rời rạc ở từng trang):
1. `Button.tsx`: 5 biến thể cố định (`primary`, `secondary-outline`, `success`, `danger-outline`, `ghost`) + trạng thái `loading` (spinner) và `disabled`.
2. `ProductCard.tsx`: Dùng chung cho Trang Chủ, Trang Danh mục, Trang Gian hàng Shop, và mục Gợi ý mua kèm.
3. `ShopCard.tsx`: Dùng chung cho khối 3 Shop ở Trang Chủ và Trang Danh sách Shop.
4. `PaginationBar.tsx`: Dùng chung cho mọi lưới sản phẩm (`12/trang`) và mọi bảng quản trị (`10/trang`).
5. `StatusBadge.tsx`: Dùng chung bảng màu trạng thái cho cả Buyer, Shop và Admin (`VERIFIED`, `PENDING_KYB`, `PENDING_REVIEW`, `APPROVED`, `REJECTED`, `ACTIVE`, `SUSPENDED`, `AWAITING_TRANSFER`, `CONFIRMED`, `DELIVERED`, `PAID_OUT`).
6. `ImageUploader.tsx`: Component kéo-thả / chọn file ảnh, kiểm tra định dạng & dung lượng ≤ 5MB, preview ảnh, gọi `POST /api/v1/uploads/image` (Local) hoặc S3 Presigned URL (AWS).
7. `LoginModal.tsx`: Popup đăng nhập / đăng ký nhanh bật lên khi Guest bấm `Thêm vào giỏ`, `Mua ngay`, `Chat`, hoặc `Lưu Voucher`.
8. `ConfirmReasonModal.tsx`: Modal xác nhận kèm ô nhập lý do bắt buộc dùng chung khi Admin bấm `Từ chối Shop`, `Từ chối Sản phẩm`, `Khóa Shop`, `Từ chối Khiếu nại`, hoặc Approver bấm `Từ chối PR`.

---

## 10. Checklist 8 Mảnh ghép Thực tế đã Đồng bộ & Phạm vi Giai đoạn sau

### 10.1. 8 Mảnh ghép Logic Thực tế (Thực hiện ngay trong đợt N1 → N6)
- [ ] **1. Nạp tiền vào Ví B2B (`Top-up` qua VietQR):** Sinh QR Vietcombank (`9344566957` — `TRAN THANH LUON`, nội dung `TOPUP-{companyId}-{code}`) → cộng vào `Customer_Wallets` & ghi `Wallet_Transactions`.
- [ ] **2. Thanh toán Công nợ Net-30 (`Repay Credit`):** Cho phép trả `used_credit` qua VietQR hoặc Ví để giải phóng hạn mức tín dụng.
- [ ] **3. Khách hàng tự Hủy đơn (`Cancel Order`):** Cho phép hủy khi đơn còn `AWAITING_TRANSFER` hoặc `CONFIRMED` (trước `IN_TRANSIT`) → chạy Saga `C3 → C2 → C1` (hoàn tiền / mở khóa hạn mức + trả tồn kho + báo Shop).
- [ ] **4. Chuông Thông báo Khách hàng (`Buyer Notifications`):** Báo khi Admin duyệt KYB, Approver duyệt/từ chối PR, Shop gửi báo giá RFQ, Shop giao hàng, Admin hoàn tiền RMA.
- [ ] **5. Hồ sơ, Sổ Địa chỉ nhận hàng, Thông tin xuất Hóa đơn VAT & Đổi mật khẩu:** `/profile` cho Khách hàng và `/seller/profile` (cấu hình Logo, Banner, mô tả, kho, STK Payout) cho Chủ Shop.
- [ ] **6. Xem & In / Tải Hóa đơn VAT (PDF) + Xuất báo cáo CSV:** Mẫu hóa đơn VAT chuẩn doanh nghiệp cho Buyer/Kế toán và nút `Xuất CSV` đơn hàng/đối soát cho Chủ Shop & Admin.
- [ ] **7. `ProtectedRoute` chặn truy cập chéo URL & Cố định cổng `localhost:3000`:** Bảo vệ route theo Role (`Guest` / `Buyer` / `Shop` / `Admin`) và xóa file `frontend/vite.config.js` thừa.
- [ ] **8. Footer chuẩn sàn TMĐT, `EmptyState` & `SkeletonLoader`:** Đồng bộ trải nghiệm người dùng hoàn thiện trên toàn bộ các trang.

### 10.2. Phần Phát triển Nâng cao (Để dành cho giai đoạn sau)
- Tích hợp Webhook ngân hàng thật (SePay / Casso / VietQR Pro) tự động xác nhận chuyển khoản Vietcombank `9344566957`.
- Deploy production full-stack lên AWS Cloud (`aws/scripts/deploy.ps1`) + gắn tên miền HTTPS.
- Nâng cấp AI Copilot lên **Amazon Bedrock (Claude / Titan)**.
- WebSocket Realtime + Email/SMS tự động qua **Amazon SES / SNS**.
