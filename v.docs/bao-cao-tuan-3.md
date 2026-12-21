# Báo Cáo Tiến Độ Tuần 3/4

- **Đề tài:** Shopping Cart and Payment Using the Saga Pattern with Step Functions (with Transaction Compensation) — *OfficeHub B2B Enterprise*
- **Nhóm:** Serverless
- **Repository GitHub:** https://github.com/TLuon/b2b-ecommerce-aws
- **Nhánh chính đã merge (Tuần 3):** https://github.com/TLuon/b2b-ecommerce-aws/tree/main (tích hợp từ `dev`)
- **Thư mục minh chứng Tuần 3:** https://github.com/TLuon/b2b-ecommerce-aws/tree/main/evidence/week-3

---

## 1. Thành viên, Phân công & Phân rã Thời gian làm việc thực tế (Tuần 3)

Trong Tuần 3, nhóm triển khai kiến trúc **4 khu vực độc lập** (Trang Khách công khai, Portal Khách hàng, Portal Chủ Shop, Portal Admin) theo đúng tỷ lệ **Phát 40% / Luôn 60%** trên nhánh `dev` và hoàn tất merge về nhánh `main`.

### 1.1 Bảng tổng hợp Commit & Giờ làm việc (Tuần 3)

| Thành viên | MSSV | Vai trò & Nhánh Git | Commit Tuần 3 | Tổng giờ thực tế |
|---|---|---|---|---|
| **Châu Minh Phát** | 24110294 | Người A (40%) — Media WebP, Upload/Phân trang, Shop CRUD, Duyệt Shop/SKU, 10 màn hình Shopee × Lazada (`dev` → `main`) | `628fbbb` | **12 giờ** |
| **Trần Thanh Luôn** | 24110280 | Người B (60%) — Auth JWT, 4 Layout Shell, Ví/VietQR/Cancel Saga, Profile/Chuông, Dashboards, AWS S3/CloudFront & Sync A+B (`dev` → `main`) | `32f16f0`, `e28290d`, `24f94ac` | **15 giờ** |

### 1.2 Phân rã giờ làm việc theo từng hạng mục công việc

#### Châu Minh Phát (MSSV: 24110294 — Tổng: 12 giờ)
| Hạng mục công việc | Chi tiết thực hiện | Thời gian |
|---|---|---|
| **A1 — Chuẩn hóa 1 cổng & Bộ Media WebP** | Xóa `vite.config.js` trùng, cấu hình proxy `/static` trên cổng `3000`; viết `scripts/prepare_media_assets.py` sinh 55 ảnh `.webp` (4 shop, 3 banner, 11 SKU × 4 ảnh) và `backend/database/media_seed.py`. | **2.0 giờ** |
| **A2 — Upload API & Catalog Phân trang** | Mount `/static` trong `local_runner.py`; tạo `backend/api/uploads.py` (`/uploads/image`, `/uploads/presigned-url`); nâng cấp `catalog_cart.py` lọc `approval_status == "APPROVED"`, sắp xếp & phân trang `{ items, pagination }`. | **2.5 giờ** |
| **A3 — Shop CRUD & Admin Kiểm duyệt** | Mở rộng `shops_ops.py` (`/shops/register`, `/shops/{id}/profile`, CRUD sản phẩm `PENDING_REVIEW`, `/inventory`) và `admin.py` (`/admin/shops/{id}/review`, `/admin/products`, `/admin/products/{sku}/review` kèm xóa Redis cache). | **2.5 giờ** |
| **A4 — Bộ 7 UI Components Shopee × Lazada** | Xây dựng `ProductCard`, `ShopCard`, `PaginationBar`, `ImageUploader`, `EmptyState`, `SkeletonLoader`, `Footer` trong `frontend/src/components/ui/`. | **2.0 giờ** |
| **A5 & A6 — 10 Trang Portal & Unit Test** | Xây dựng 5 trang Guest/Register (`/`, `/catalog`, `/shops/:shopId`, `/products/:sku`, `/register-shop`), 3 trang Seller (`/seller/products`, `/inventory`, `/profile`), 2 trang Admin (`/admin/shops`, `/admin/product-approvals`) và `tests/unit/test_week3_person_a.py`. | **3.0 giờ** |

#### Trần Thanh Luôn (MSSV: 24110280 — Tổng: 15 giờ)
| Hạng mục công việc | Chi tiết thực hiện | Thời gian |
|---|---|---|
| **B0 & B1 — Auth JWT & Protected Routes** | Xây dựng `backend/api/auth.py`, `common/security.py`, `LoginPage`, `RegisterBuyerPage`, `LoginModal` và `ProtectedRoute` tách biệt 4 khu vực. | **3.0 giờ** |
| **B2 & B3 — VietQR, Ví, Cancel Saga & Thông báo** | Nâng cấp `orders.py` & `wallet.py` (nạp tiền VietQR, trả nợ Net-30, hủy đơn hoàn tiền Saga `C3→C2→C1`), `profile_notifications.py` và chuông thông báo Buyer. | **3.5 giờ** |
| **B4 & B5 — 4 Layout Shell & Dashboards** | Xây dựng `PublicBuyerLayout`, `SellerSidebarLayout`, `AdminSidebarLayout`, `OrdersPage`, `ProfilePage`, `SellerDashboardPage`, `AdminDashboardPage`, `AdminOrdersPage`. | **3.5 giờ** |
| **B6 & B7 — AWS SAM Media/CloudFront & E2E Tests** | Bổ sung `OfficeHubMediaBucket`, `OfficeHubMediaCdn`, `UploadsFunction` vào `aws/template.yaml`; viết `test_auth.py`, `test_financial_flows.py`, `test_v2_e2e_flows.py`. | **2.5 giờ** |
| **Merge `dev` → `main` & Fix đồng bộ A+B** | Hợp nhất code A + B (`e28290d`), xử lý các lỗi đồng bộ `BUG-01..BUG-07`, cô lập session multi-tab và đẩy lên `main` (`24f94ac`). | **2.5 giờ** |

---

## 2. Kết quả thực hiện kỹ thuật trong Tuần 3

- **Phân tách 4 khu vực Portal độc lập:**
  1. **Guest Công khai:** Trang chủ (`/`), Danh mục phân trang & lọc giá (`GET /api/v1/products?page=...&sortBy=...`), Chi tiết Shop (`/shops/:shopId`), Chi tiết Sản phẩm (`/products/:sku`), Đăng ký Mở Shop (`/register-shop`). Khách vãng lai bấm mua hàng / giỏ hàng được điều hướng qua `LoginModal` (`requireAuthOrRun`).
  2. **Buyer Portal (đã đăng nhập):** Giỏ hàng đa shop, Checkout VietQR / Ví / Net-30, Theo dõi đơn hàng & Hủy đơn kích hoạt Saga bù trừ (`C3 → C2 → C1`), Ví sàn & Trả nợ công nợ, Chuông thông báo & Đấu thầu RFQ.
  3. **Seller Portal (`SHOP_OWNER`):** Dashboard doanh thu, Quản lý Sản phẩm (`PENDING_REVIEW` → chờ Admin duyệt), Quản lý Tồn kho (`available_qty`, `locked_qty`, `version`), Cấu hình thương hiệu Shop (Logo/Banner WebP) & Xuất hóa đơn GTGT.
  4. **Admin Portal (`PLATFORM_ADMIN`):** Dashboard sàn, Duyệt KYB doanh nghiệp, Duyệt mở Gian hàng mới (`/admin/shops`), Kiểm duyệt sản phẩm mới (`/admin/product-approvals`) tự động xóa Redis cache, Quản lý đơn hàng & Payout 5%.
- **Kết quả kiểm thử trên nhánh `main` (`24f94ac`):**
  - `pytest tests/unit/ -v`: **86/86 PASSED** (bao gồm toàn bộ test cũ + test Auth JWT, Financial Flows, Profile/Notifications, Week 3 Person A và E2E Flows).
  - `cd frontend && npm run build` (`tsc --noEmit && vite build`): **0 lỗi** (1641 modules transformed, bundle thành công).

---

## 3. Minh chứng trực quan (Evidence Week 3)

Toàn bộ ảnh chụp & log lưu tại [`evidence/week-3/`](https://github.com/TLuon/b2b-ecommerce-aws/tree/main/evidence/week-3):

- **Kết quả chạy 86/86 Unit & E2E Tests trên `main` (`24f94ac`):**
  ![Pytest 86 Passed](https://raw.githubusercontent.com/TLuon/b2b-ecommerce-aws/main/evidence/week-3/01-pytest-86-passed.png)
- **Kết quả Build Frontend (`tsc --noEmit && vite build` — 0 lỗi):**
  ![Vite Build 0 Errors](https://raw.githubusercontent.com/TLuon/b2b-ecommerce-aws/main/evidence/week-3/03-vite-build-0-errors.png)
- **Lịch sử Commit Tuần 3 của Phát & Luôn trên nhánh `main`:**
  ![Git Commits Week 3](https://raw.githubusercontent.com/TLuon/b2b-ecommerce-aws/main/evidence/week-3/02-git-commits-week3.png)

- Log chi tiết: [`pytest-main-86-passed.txt`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/evidence/week-3/pytest-main-86-passed.txt) | [`vite-build-week3.txt`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/evidence/week-3/vite-build-week3.txt) | [`git-commits-week3.txt`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/evidence/week-3/git-commits-week3.txt)

---

## 4. Khai báo công cụ AI (Viết trực tiếp trong báo cáo)

### 4.1 Google Antigravity (Gemini 4 Hydrogen / Gemini 4 Neon)
- **Mức độ sử dụng:** Hỗ trợ sinh mã nguồn khung giao diện React TypeScript, sinh script tạo dữ liệu ảnh WebP và kiểm tra lỗi tích hợp khi ghép nhánh.
- **Prompt đã dùng:** Hỗ trợ triển khai các đầu việc A1–A6 trong `v.docs/task_new/A.md` (upload WebP, phân trang catalog, duyệt Shop/SKU, bộ 7 UI components Shopee × Lazada) và hỗ trợ B0–B7 đồng bộ Auth/Layout/Saga hủy đơn.
- **Nội dung AI tạo ra:**
  - Gợi ý cấu trúc router `uploads.py`, helper `media_seed.py`, bộ 7 component UI và khung 10 trang React theo hệ thống thiết kế Shopee × Lazada.
  - Gợi ý kịch bản kiểm thử tự động `test_week3_person_a.py` và rà soát lỗi tương thích `LocalSQLiteClient` (`put_item` vs `update_item`).
- **Phần sinh viên tự sửa / hoàn thiện:**
  - Tự sửa lỗi `AttributeError` khi gọi `update_item` trên `LocalSQLiteClient`, bổ sung `python-multipart` và `Pillow` vào `backend/requirements.txt`.
  - Tự kiểm thử toàn bộ hệ thống trên `main` (`86/86` pytest PASSED, `tsc --noEmit && vite build` 0 lỗi), rà soát phân quyền 4 khu vực portal và tự đối chiếu log/commit thực tế.

### 4.2 ChatGPT (GPT-5.6 Sol)
- **Mức độ sử dụng:** Hỗ trợ rà soát bố cục báo cáo Tuần 3 theo nhận xét của giảng viên hướng dẫn.
- **Prompt đã dùng:** Chuẩn hóa cấu trúc báo cáo Markdown Tuần 3 theo yêu cầu của thầy (phân rã giờ làm việc theo từng hạng mục, đưa mục khai báo AI vào trực tiếp body báo cáo, kiểm tra đủ link minh chứng).
- **Nội dung AI tạo ra:** Khung sườn bảng phân rã giờ và checklist đối chiếu tiêu chí nghiệm thu Tuần 3.
- **Phần sinh viên tự sửa / hoàn thiện:** Tự điền toàn bộ mã commit thực tế (`628fbbb`, `32f16f0`, `e28290d`, `24f94ac`), số giờ phân rã chi tiết của từng thành viên và đính kèm minh chứng thực tế trong `evidence/week-3/`.

---

## 5. Kế hoạch thực hiện Tuần 4 (Tuần cuối)
1. **Kiểm thử tổng thể & Hoàn thiện luồng End-to-End trên giao diện Web (4 khu vực):** Chạy thử nghiệm toàn bộ kịch bản Guest → Đăng nhập/Đăng ký → Đặt đơn đa shop → VietQR/Ví/Net-30 → Hủy đơn Saga → Seller giao hàng & Hóa đơn VAT → Admin đối soát Payout & Chaos Panel.
2. **Đóng gói & Deploy AWS hoàn chỉnh:** Cập nhật stack SAM/Lambda/S3 Media mới nhất lên AWS Academy Learner Lab và kiểm chứng vận hành live.
3. **Hoàn thiện Tài liệu & Slide/Video Demo nghiệm thu:** Tổng hợp báo cáo tổng kết đồ án, sơ đồ kiến trúc cuối cùng và kiểm tra sạch sẽ repo trước khi bảo vệ.
