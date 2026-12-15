# NHIỆM VỤ THÀNH VIÊN B (60% Khối lượng) — Xác thực & Phân quyền 3 Portal, Giỏ hàng, Thanh toán VietQR (Vietcombank 9344566957 - TRAN THANH LUON), Ví/Net-30, Đơn hàng, Hóa đơn VAT, Đối soát & Cloud Ops

> **Tài liệu gốc:** [task_new.md](file:///c:/Users/ADMIN/OneDrive/Desktop/b2b-ecommerce-aws/v.docs/task_new/task_new.md)  
> **Phạm vi phụ trách (60% — Full-stack Auth + Thanh toán + Tài chính + Vận hành + Cloud):**
> - **Bắt buộc cốt lõi:** Toàn bộ hệ thống **Thanh toán & Tài chính** — **VietQR Vietcombank (`9344566957` — `TRAN THANH LUON`)**, Ví B2B (thanh toán + **Nạp tiền Top-up qua VietQR**), Công nợ Net-30 (**Thanh toán công nợ trả hạn mức**), Giỏ hàng đa Shop + Voucher, **Hủy đơn hàng (Saga `C3→C2→C1`)**, **Hóa đơn VAT (lưu trữ & Xem/In PDF)**, và **Đối soát Payout (kèm Xuất CSV)**.
> - **Xác thực & Phân quyền 3 Portal:** API `/login`, `/register`, `/register-shop`, `/me`, `/change-password`; `LoginModal` (Popup đăng nhập khi Guest bấm thêm giỏ), `ProtectedRoute` chặn truy cập chéo URL, và 3 Layout Shell độc lập (Guest/Buyer, Seller Sidebar, Admin Sidebar).
> - **Quy trình B2B & Vận hành:** Sổ địa chỉ & Thông tin VAT (`/profile`), **Chuông thông báo Khách hàng**, Duyệt PR, Đấu thầu RFQ, Hậu mãi RMA & Trọng tài hoàn tiền, Portal Shop (phần Đơn hàng/Giao vận/Deliver xuất Hóa đơn/Voucher/RFQ/Chat/Đối soát), Portal Admin (Dashboard, KYB, Đơn hàng, Tranh chấp, Payout, Cloud Ops), và cập nhật `aws/template.yaml` (S3 Media Bucket + CloudFront).

---

## 1. Quy ước Đồng bộ & Vùng File sở hữu (Tránh xung đột với Người A)

- **File Người B sở hữu chính:**
  - Backend: `backend/api/auth.py`, `backend/api/profile_notifications.py` (Sổ địa chỉ, Thông tin VAT, Chuông thông báo Buyer), cập nhật `backend/common/vietqr.py` (`Vietcombank - 9344566957 - TRAN THANH LUON`), `backend/api/wallet.py` (thêm `topup` & `repay-credit`), `backend/api/orders.py` (thêm `cancel` chạy Saga `C3→C2→C1` & phân trang đơn hàng + xuất dữ liệu Hóa đơn VAT), `backend/api/shops_ops.py` (chỉ phần giao vận/deliver xuất hóa đơn & đối soát), `backend/api/admin.py` (KYB, Tranh chấp, Payout, Dashboard KPI, Chaos), `aws/template.yaml`.
  - Frontend:
    - Core UI & Auth: `frontend/src/components/ui/{Button,StatusBadge,ConfirmReasonModal,LoginModal}.tsx`, `frontend/src/components/layout/{PublicBuyerLayout,SellerSidebarLayout,AdminSidebarLayout,ProtectedRoute}.tsx`, `frontend/src/stores/authStore.ts` (xuất hàm `requireAuthOrRun(action)` cho Người A gọi!).
    - Các trang: `/login`, `/register`, `/cart`, `/checkout` (VietQR), `/orders` (kèm Hủy đơn & In Hóa đơn VAT), `/wallet` (kèm Top-up & Trả nợ Net-30), `/profile`, `/purchase-requests`, `/tenders`, `/post-sale`, `/seller/{dashboard,orders,vouchers,tenders,chat,settlements}`, `/admin/{dashboard,kyb,orders,disputes,settlements,cloud-ops}`, và `frontend/src/App.tsx`.
- **Hợp đồng giao tiếp với Người A (Bắt buộc khớp):**
  1. Xuất sẵn `useAuthStore.getState().requireAuthOrRun(fn)` và `LoginModal` ngay từ **Task B1/B4** để các trang Trang Khách / Chi tiết SP của Người A bấm `Thêm vào giỏ` là bật Popup Login chạy ngay.
  2. Xuất sẵn `Button`, `StatusBadge`, `ConfirmReasonModal` và 3 Layout Shell (`PublicBuyerLayout`, `SellerSidebarLayout`, `AdminSidebarLayout`) để các trang của Người A bọc vào đồng bộ 100% theo Design System Mục 9.
  3. Mọi trang quản trị của B dùng `PaginationBar` (`10 dòng/trang`) và `EmptyState` / `SkeletonLoader` do Người A tạo.

---

## 2. Thứ tự Thực hiện Chi tiết (7 Task tuần tự `B1` → `B7`)

### Task B1 (Làm trước tiên — Mốc Sync 1): Backend Auth (Đăng nhập, Đăng ký Khách/Shop, Đổi mật khẩu) & Cập nhật VietQR chuẩn
- **Mục tiêu:** Có ngay hệ thống đăng nhập thật (1 Admin, 3 Shop, Khách hàng + Đăng ký mới) và cấu hình VietQR tài khoản thật.
- **Công việc cụ thể:**
  1. Tạo `backend/api/auth.py` và mount vào `backend/local_runner.py`:
     - Seed sẵn `email` + `password_hash` (`123456`) cho `admin@officehub.vn` (`u-platform`), 3 Shop (`anphat@officehub.vn`, `minhlong@officehub.vn`, `hoanggia@officehub.vn`), và 5 tài khoản Khách B2B (`muahang@saoviet.vn`, `duyet@saoviet.vn`, `ketoan@saoviet.vn`, `binhminh@company.vn`, `tanphat@company.vn`).
     - `POST /api/v1/auth/login`: Kiểm tra email/password → trả JWT token + user profile (kèm `kybStatus`, `shopStatus`).
     - `POST /api/v1/auth/register`: Đăng ký Khách hàng B2B mới → tạo `B2B_Companies` (`PENDING_KYB`, `credit_limit=0`) + `B2B_Users` (`COMP_ADMIN`) + `Customer_Wallets` (`balance=0`) + gửi thông báo tới Admin.
     - `POST /api/v1/auth/register-shop`: Đăng ký mở Shop mới → tạo `Shops` (`PENDING_APPROVAL`, kèm `logo_url`, `banner_url`, `license_url` từ API upload của A) + `B2B_Users` (`SHOP_OWNER`).
     - `GET /api/v1/auth/me` & `POST /api/v1/auth/change-password`.
     - Cập nhật `backend/common/authz.py`: Ưu tiên đọc `Authorization: Bearer <JWT>` (giữ fallback `X-Demo-User` cho 66 unit test cũ không bị vỡ!).
  2. **Cập nhật VietQR chuẩn (`backend/common/vietqr.py` & `backend/database/seed_person_a.py`):**
     - `bankId`: `"vietcombank"` (BIN `970436`)
     - `accountNo`: `"9344566957"`
     - `accountName`: `"TRAN THANH LUON"`
     - Hỗ trợ hàm `generate_vietqr_payload(amount, add_info, purpose)` dùng chung cho cả **Thanh toán đơn hàng (`orderId`)**, **Nạp tiền Ví (`TOPUP-...`)**, và **Trả nợ Net-30 (`REPAY-...`)**.
- **Nghiệm thu B1:** Test login 1 Admin + 3 Shop + Khách, đăng ký mới, đổi mật khẩu, và kiểm tra URL QR sinh ra đúng `vietcombank-9344566957-compact2.png?...&accountName=TRAN%20THANH%20LUON`.

### Task B2: Backend Tài chính Khép kín (Nạp tiền Ví, Trả nợ Net-30, Hủy đơn Saga `C3→C2→C1`, Hóa đơn VAT & Phân trang Đơn hàng)
- **Mục tiêu:** Khép kín toàn bộ vòng đời tiền tệ & đơn hàng thực tế.
- **Công việc cụ thể:**
  1. **Ví & Công nợ (`backend/api/wallet.py`):**
     - `POST /api/v1/wallet/topup/init`: Tạo yêu cầu nạp tiền vào Ví → trả mã VietQR `Vietcombank - 9344566957 - TRAN THANH LUON` với nội dung `TOPUP-{companyId}-{code}`.
     - `POST /api/v1/wallet/topup/confirm`: Xác nhận nạp tiền → cộng `balance` trong `Customer_Wallets` (Optimistic Lock) & ghi `Wallet_Transactions`.
     - `POST /api/v1/wallet/repay-credit`: Trả công nợ `used_credit` của Net-30 (qua Ví hoặc xác nhận VietQR `REPAY-...`) → giảm `used_credit`, mở lại `available_credit`.
  2. **Đơn hàng, Hủy đơn & Hóa đơn VAT (`backend/api/orders.py` & `backend/api/shops_ops.py`):**
     - Bổ sung phân trang (`page`, `pageSize=10`, `status`, `search`) cho `GET /api/v1/orders`.
     - Thêm **`POST /api/v1/orders/{order_id}/cancel`**: Chỉ cho hủy khi `order_status` là `AWAITING_TRANSFER` hoặc `CONFIRMED` và chưa có lô hàng nào ở trạng thái `IN_TRANSIT`/`DELIVERED` → Tự động chạy bù trừ **Saga `C3` (hoàn Ví / mở khóa Net-30) → `C2` (trả tồn kho) → `C1` (hủy đơn)** + bắn thông báo hủy sang `Shop_Notifications`.
     - Thêm **`GET /api/v1/orders/{order_id}/invoices`** & sinh hóa đơn VAT chuẩn (`HD-{SHOP}-{YYYY}-{SEQ}` lưu đầy đủ thông tin công ty mua, MST, Shop bán, danh sách `B2B_Order_Items` snapshot, VAT 8%/10%, tổng tiền) để Frontend hiển thị & In/Tải PDF.

### Task B3: Backend Sổ Địa chỉ, Thông tin VAT, Chuông Thông báo Khách hàng & KPI Dashboard
- **Mục tiêu:** Hoàn thiện trải nghiệm B2B thực tế cho Buyer, Shop và Admin.
- **Công việc cụ thể:**
  1. Tạo `backend/api/profile_notifications.py`:
     - Sổ địa chỉ nhận hàng: `GET / POST / PUT / DELETE /api/v1/profile/addresses` (chọn địa chỉ mặc định).
     - Thông tin xuất Hóa đơn VAT công ty: `GET / PUT /api/v1/profile/invoice-info` (Tên công ty, MST, Địa chỉ thuế, Email nhận hóa đơn).
     - **Chuông Thông báo Khách hàng:** `GET /api/v1/notifications` & `PATCH /api/v1/notifications/{notif_id}/read`.
  2. Gắn phát thông báo Buyer vào các sự kiện: Admin duyệt KYB (`admin.py`), Approver duyệt/từ chối PR (`purchase_requests.py`), Shop gửi báo giá RFQ (`tenders.py`), Shop giao hàng/Deliver (`shops_ops.py`), Admin duyệt hoàn tiền tranh chấp (`reviews_tickets.py`).
  3. Thêm `GET /api/v1/admin/dashboard/summary` và `GET /api/v1/seller/dashboard/summary` trả số liệu KPI thật (GMV, hoa hồng, số đơn mới, số Shop/SP/KYB chờ duyệt).

### Task B4 (Mốc Sync 2): Core UI Kit, 3 Portal Layouts, `ProtectedRoute`, `/login`, `/register` & `LoginModal`
- **Mục tiêu:** Dựng bộ khung giao diện đồng bộ Mục 9 (`task_new.md`) và tách biệt hoàn toàn 3 Portal.
- **Công việc cụ thể:**
  1. Tạo `frontend/src/components/ui/{Button,StatusBadge,ConfirmReasonModal,LoginModal}.tsx`.
  2. Nâng cấp `frontend/src/stores/authStore.ts`: Lưu JWT vào `localStorage`, hỗ trợ `login`, `register`, `logout`, và xuất **`requireAuthOrRun(pendingAction)`** (tự mở `LoginModal` khi Guest bấm Thêm giỏ ở trang của A, đăng nhập xong tự thực thi `pendingAction`!).
  3. Tạo 3 Layout độc lập trong `frontend/src/components/layout/`:
     - `PublicBuyerLayout.tsx`: Header 2 tầng chuẩn Shopee (Top Utility Bar + Main Header có Search 55%, AI Copilot, Chuông thông báo Buyer, Ví, Giỏ hàng badge đỏ) + Sub-Nav Buyer (chỉ hiện khi đã login) + `Footer` (của A).
     - `SellerSidebarLayout.tsx`: Sidebar trắng viền cam (hiển thị đúng tên Shop đang login + Chuông đơn mới + nút `Đăng xuất`).
     - `AdminSidebarLayout.tsx`: Sidebar Navy `slate-900` (có badge đếm số Shop/SP/KYB/Tranh chấp chờ duyệt + nút `Đăng xuất`).
  4. Tạo `ProtectedRoute.tsx` chặn truy cập chéo URL theo Role và cập nhật toàn bộ routing trong `frontend/src/App.tsx`.
  5. Tạo trang `/login` (kèm 5 nút điền nhanh tài khoản Demo: Admin, 3 Shop, Khách Sao Việt) và `/register` (Đăng ký Khách hàng B2B mới).

### Task B5: Frontend Portal Khách hàng — Giỏ hàng (`/cart`), Thanh toán VietQR (`/checkout`), Đơn hàng & Hóa đơn (`/orders`), Ví & Công nợ (`/wallet`), Hồ sơ (`/profile`)
- **Mục tiêu:** Khép kín 100% luồng mua sắm & tài chính của Khách hàng theo đúng Design System Mục 9.
- **Công việc cụ thể:**
  1. **`/cart`:** Gom nhóm sản phẩm theo từng Shop, checkbox chọn món, nút `[-][qty][+]` chuẩn MOQ/bội số, nút `Xóa`, chọn Voucher Shop & Voucher Sàn, khung tổng kết tiền sticky bên phải, nút `Tiến hành Thanh toán` hoặc `Gửi duyệt PR`.
  2. **`/checkout`:** Chọn địa chỉ giao từ Sổ địa chỉ, chọn 3 phương thức (`VietQR Vietcombank`, `Ví OfficeHub`, `Net-30`). Khi chọn **VietQR**: hiện ảnh QR động **Vietcombank `9344566957` — `TRAN THANH LUON`**, số tiền, nội dung = Mã đơn, nút Copy từng dòng, đồng hồ 15 phút, nút `Tôi đã chuyển khoản (Xác nhận)` & `Hủy giao dịch` + `SagaTracePanel`.
  3. **`/orders`:** Bảng phân trang `10 đơn/trang`, tab lọc trạng thái, nút `Quét lại VietQR`, **`Hủy đơn hàng`**, **`Xem & In / Tải Hóa đơn VAT (PDF)`** (mẫu hóa đơn đỏ doanh nghiệp in trực tiếp `window.print()` / xuất PDF), `Đánh giá`, `Khiếu nại RMA`, `Mua lại`.
  4. **`/wallet`:** Số dư ví, Hạng thành viên, Công nợ Net-30, Modal **`Nạp tiền vào Ví` (hiện QR Vietcombank `9344566957` — `TRAN THANH LUON`)**, Modal **`Thanh toán Công nợ Net-30`**, lịch sử giao dịch phân trang `10/trang`.
  5. **`/profile`:** Quản lý Sổ địa chỉ nhận hàng, Thông tin xuất Hóa đơn VAT, và Đổi mật khẩu; hoàn thiện nâng cấp `/purchase-requests`, `/tenders`, `/post-sale` dùng `PaginationBar` & `Button` chuẩn.

### Task B6: Frontend Portal Chủ Shop (Đơn hàng, Vận hành & Doanh thu) & Portal Admin (Dashboard, KYB, Đơn hàng, Tranh chấp, Payout, Cloud Ops)
- **Mục tiêu:** Ghép đầy đủ luồng xử lý đơn, xuất hóa đơn, đối soát & quản trị toàn sàn.
- **Công việc cụ thể:**
  1. **Portal Shop:**
     - `/seller/dashboard`: 4 thẻ KPI + Chuông thông báo đơn mới.
     - `/seller/orders`: Bảng đơn hàng của riêng Shop (phân trang `10/trang`), nút `Đóng gói` → `Giao vận` → **`Xác nhận Đã giao (Deliver)`** (tự xuất Hóa đơn VAT & tạo bản ghi đối soát), kèm nút **`Xuất CSV`**.
     - `/seller/settlements`: Bảng đối soát hoa hồng 5–6%, thực nhận, kèm nút **`Xuất CSV`**; nâng cấp `/seller/vouchers`, `/seller/tenders`, `/seller/chat` vào `SellerSidebarLayout`.
  2. **Portal Admin:**
     - `/admin/dashboard`: Tổng quan GMV, hoa hồng, thẻ số lượng chờ duyệt (bấm nhảy thẳng tới trang duyệt).
     - `/admin/kyb`: Duyệt công ty mới đăng ký & cấp/điều chỉnh hạn mức Net-30.
     - `/admin/orders`, `/admin/disputes`, `/admin/settlements`: Quản lý đơn/hóa đơn toàn sàn (có `Truy vết Saga` + **`Xuất CSV`**), Trọng tài hoàn tiền Ví & trừ đối soát, Chi trả Payout cho Shop (**`Xuất CSV`**).
     - `/admin/cloud-ops`: Saga Trace, Chaos Panel, Athena SQL, Reset Demo.

### Task B7 (Mốc Sync Cuối): Cập nhật AWS SAM (`aws/template.yaml`) & Tổng kiểm thử 6 Luồng Liên kết Chéo
- **Mục tiêu:** Đảm bảo cả phần Cloud IaC và 6 luồng E2E A ↔ B đều chạy xanh 100%.
- **Công việc cụ thể:**
  1. Bổ sung `OfficeHubMediaBucket` (S3) + `OfficeHubMediaCdn` (CloudFront) và `UploadsFunction` vào `aws/template.yaml`.
  2. Viết test E2E xác minh trọn vẹn 6 luồng trong `task_new.md` (Auth → Đăng ký Shop/SP → Admin duyệt → Guest thêm giỏ bật Login → Thanh toán VietQR `9344566957` → Nạp tiền Ví → Trả nợ Net-30 → Hủy đơn Saga → Deliver xuất Hóa đơn VAT → Admin Payout).
  3. Chạy `pytest tests/unit/ -v`, `run_local_flash_load.py`, `cd frontend; & npm.cmd run build`.

---

## 3. Lịch trình Phối hợp & 3 Mốc Ghép nhánh (Sync Checkpoints) giữa A và B

| Mốc Sync | Người A (40%) hoàn thành | Người B (60%) hoàn thành | Kết quả sau khi ghép nhánh `dev` |
| :--- | :--- | :--- | :--- |
| **Sync 1 (Nền tảng Data & Auth)** | **A1 + A2** (Ảnh 3 Shop + 12–15 SKU, `uploads.py`, phân trang Catalog, xóa `vite.config.js`). | **B1 + B2 + B3** (`auth.py`, VietQR `9344566957 - TRAN THANH LUON`, Top-up Ví, Trả nợ Net-30, Hủy đơn Saga, Hóa đơn VAT, Sổ địa chỉ, Chuông Buyer). | Toàn bộ Backend API + Data + Ảnh hoàn chỉnh 100%. |
| **Sync 2 (UI Kit & Trang Khách)** | **A3 + A4 + A5** (API duyệt Shop/SP, `ProductCard`/`ShopCard`/`PaginationBar`/`ImageUploader`/`Footer`, Trang Khách `/`, `/catalog`, `/shops/:id`, `/products/:sku`, `/register-shop`). | **B4 + B5** (`Button`/`StatusBadge`/`LoginModal`, 3 Layout Shell, `ProtectedRoute`, `/login`, `/register`, `/cart`, `/checkout` VietQR, `/orders` + Hóa đơn, `/wallet` + Top-up, `/profile`). | Khách vãng lai lướt 3 Shop có ảnh thật → bấm Thêm giỏ bật Login Popup → đặt hàng thanh toán VietQR → xem Hóa đơn VAT & Hủy đơn thông suốt! |
| **Sync 3 (Portal Shop, Admin & Chốt)** | **A6** (`/seller/products`, `/seller/inventory`, `/seller/profile`, `/admin/shops`, `/admin/product-approvals`). | **B6 + B7** (`/seller/dashboard`, `/seller/orders`, `/seller/settlements` + CSV, `/admin/dashboard`, `/admin/kyb`, `/admin/orders`, `/admin/disputes`, `/admin/settlements` + CSV, `/admin/cloud-ops`, `aws/template.yaml`, E2E test). | Toàn bộ 3 Portal + 6 Luồng Liên kết Chéo + AWS Cloud hoàn thiện 100%, sẵn sàng demo & merge `main`. |

---

## 4. Checklist Nghiệm thu của Thành viên B (60%)
- [ ] Đăng nhập/Đăng ký thật cho 1 Admin, 3 Shop, Khách hàng mới + Đổi mật khẩu + `ProtectedRoute` chặn truy cập chéo URL.
- [ ] Popup `LoginModal` tự bật khi Guest bấm Thêm giỏ/Mua ngay ở trang của A và tự thêm vào giỏ sau khi login.
- [ ] Thanh toán **VietQR Vietcombank — `9344566957` — `TRAN THANH LUON`** hoạt động cho cả Đặt hàng, Nạp tiền Ví (`Top-up`), và Trả công nợ Net-30 (`Repay`).
- [ ] Khách hàng tự Hủy đơn (`C3→C2→C1`), Xem & In/Tải Hóa đơn VAT (`HD-...`), dùng Sổ địa chỉ, nhận Chuông thông báo Buyer.
- [ ] Portal Shop xử lý đơn (`Deliver` xuất Hóa đơn & Đối soát) + Xuất CSV; Portal Admin duyệt KYB, Trọng tài, Payout + Xuất CSV + Cloud Ops.
- [ ] `pytest tests/unit/ -v`, `run_local_flash_load.py`, và `cd frontend; & npm.cmd run build` đạt **100% PASS / 0 lỗi**.
