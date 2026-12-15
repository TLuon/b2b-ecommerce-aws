# NHIỆM VỤ THÀNH VIÊN A (40% Khối lượng) — Data, Hình ảnh, Upload Media, Trang Khách, Gian hàng 3 Shop & Kiểm duyệt Shop/Sản phẩm

> **Tài liệu gốc:** [task_new.md](file:///c:/Users/ADMIN/OneDrive/Desktop/b2b-ecommerce-aws/v.docs/task_new/task_new.md)  
> **Phạm vi phụ trách (40% — Full-stack Data + Backend + Frontend + Luồng hoạt động):**
> - **Bắt buộc cốt lõi:** Cào / chuẩn bị toàn bộ **Data & Hình ảnh mặc định** cho 3 Shop (`SHOP-ANPHAT`, `SHOP-MINHLONG`, `SHOP-HOANGGIA`) và toàn bộ sản phẩm (`Products_Catalog`), Flash Sale; xây dựng hệ thống **Upload & Lưu trữ Hình ảnh** (Local + AWS S3 Presigned URL).
> - **Backend:** API Upload ảnh, Phân trang chuẩn cho Catalog/Shop, API Shop đăng sản phẩm mới (`PENDING_REVIEW`) & cập nhật tồn kho/hồ sơ Shop, API Admin duyệt Shop mới (`PENDING_APPROVAL`) & kiểm duyệt sản phẩm (`APPROVED`/`REJECTED`).
> - **Frontend (Design System Shopee × Lazada):** Bộ component trưng bày (`ProductCard`, `ShopCard`, `PaginationBar`, `ImageUploader`, `EmptyState`, `SkeletonLoader`, `Footer`), **Trang Khách công khai** (`/`, `/catalog`, `/shops/:shopId`, `/products/:sku`), trang Đăng ký mở Shop (`/register-shop`), Portal Shop (phần Sản phẩm, Tồn kho, Cấu hình Shop), và Portal Admin (phần Duyệt Shop & Kiểm duyệt Sản phẩm).

---

## 1. Quy ước Đồng bộ & Vùng File sở hữu (Tránh xung đột với Người B)

- **File Người A sở hữu chính:**
  - Data & Media: `backend/static/uploads/**`, script chuẩn bị/cào ảnh `scripts/prepare_media_assets.py`, `backend/database/media_seed.py` (cung cấp map `image_url`, `gallery_urls`, `logo_url`, `banner_url` để `seed.py` và `seed_person_a.py` nạp tự động).
  - Backend: `backend/api/uploads.py`, cập nhật `backend/api/catalog_cart.py` (phân trang + lọc `approval_status="APPROVED"`), cập nhật nhóm quản lý Shop/Sản phẩm trong `backend/api/shops_ops.py` và `backend/api/admin.py` (chỉ thêm endpoint duyệt Shop/Sản phẩm, không sửa phần Payout/KYB/Chaos của B).
  - Frontend: Xóa `frontend/vite.config.js` thừa, thêm proxy `/static` trong `frontend/vite.config.ts`; tạo `frontend/src/components/ui/{ProductCard,ShopCard,PaginationBar,ImageUploader,EmptyState,SkeletonLoader,Footer}.tsx`; các trang Guest/Catalog (`/`, `/catalog`, `/shops/:shopId`, `/products/:sku`), `/register-shop`, `/seller/{products,inventory,profile}`, `/admin/{shops,product-approvals}`.
- **Hợp đồng giao tiếp với Người B (Bắt buộc khớp tên & schema):**
  1. **Schema Ảnh & Duyệt:** Mọi sản phẩm trong `Products_Catalog` có `image_url`, `gallery_urls: list[str]`, `approval_status` (`"APPROVED"` cho data seed sẵn; `"PENDING_REVIEW"` cho sản phẩm Shop mới đăng), `rejection_reason: str | None`. Mọi Shop trong `Shops` có `logo_url`, `banner_url`, `status` (`"ACTIVE"` | `"PENDING_APPROVAL"` | `"SUSPENDED"` | `"REJECTED"`).
  2. **Chuẩn Phân trang (Pagination):** Mọi API danh sách trả `{ items, pagination: { page, pageSize, totalItems, totalPages, hasPrev, hasNext } }`.
  3. **Hàm gọi Popup Đăng nhập từ Người B:** Khi Guest bấm `Thêm vào giỏ`, `Mua ngay`, `Chat`, hoặc `Lưu Voucher` ở các trang của A, gọi `useAuthStore.getState().requireAuthOrRun(action)` do Người B cung cấp (nếu chưa login → tự bật `LoginModal` của B; đăng nhập xong tự chạy tiếp `action`).
  4. **Component cơ bản từ Người B:** Dùng chung `Button`, `StatusBadge`, `ConfirmReasonModal` và 3 Layout Shell (`PublicBuyerLayout`, `SellerSidebarLayout`, `AdminSidebarLayout`) của Người B.

---

## 2. Thứ tự Thực hiện Chi tiết (6 Task tuần tự `A1` → `A6`)

### Task A1 (Làm trước tiên — Mốc Sync 1): Cào / Chuẩn bị Bộ Hình ảnh & Data mặc định cho 3 Shop + Dọn cấu hình cổng
- **Mục tiêu:** Cung cấp đầy đủ hình ảnh thật sắc nét cho toàn bộ sản phẩm, 3 Shop và Flash Sale để cả A và B có dữ liệu đẹp ngay từ đầu.
- **Công việc cụ thể:**
  1. Xóa file `frontend/vite.config.js` thừa để cố định 1 cổng duy nhất `http://localhost:3000`, đồng thời bổ sung proxy `'/static': { target: 'http://localhost:8000', changeOrigin: true }` trong `frontend/vite.config.ts`.
  2. Cào / tải bộ ảnh chất lượng cao (định dạng `.webp`/`.jpg`, đồng nhất tỷ lệ vuông `1:1` cho sản phẩm, `16:5` cho banner) và lưu vào `backend/static/uploads/`:
     - **3 Shop:** Logo + Banner riêng cho `SHOP-ANPHAT` (Văn phòng phẩm), `SHOP-MINHLONG` (Máy in & mực in), `SHOP-HOANGGIA` (Nội thất văn phòng).
     - **Tối thiểu 12–15 SKU sản phẩm** (mỗi Shop ít nhất 4–5 SKU có 1 ảnh bìa chính + 2–3 ảnh phụ gallery: giấy A4 Double A, bút bi Thiên Long, bìa còng, máy in HP, mực in Canon 325, hộp mực HP 78A, ghế công thái học, bàn làm việc, tủ hồ sơ...).
     - **Banner Trang chủ & Flash Sale** (Hero banner + 2 banner phụ + ảnh chiến dịch `FLASH-GOLD-01`).
  3. Tạo `backend/database/media_seed.py` và móc vào `seed.py` + `seed_person_a.py` để mọi Shop/Sản phẩm khi seed đều có sẵn `image_url`, `gallery_urls`, `logo_url`, `banner_url`, `approval_status="APPROVED"`.
- **Nghiệm thu A1:** Mở `/static/uploads/...` trên `http://localhost:8000` thấy ảnh hiển thị đầy đủ; `pytest tests/unit/ -v` vẫn pass 100%.

### Task A2 (Làm ngay sau A1 — Mốc Sync 1): Backend Upload Hình ảnh & Phân trang Catalog/Shop
- **Mục tiêu:** Cho phép upload ảnh thật từ máy tính (Local & AWS S3 Presigned URL) và phân trang chuẩn cho Trang Khách.
- **Công việc cụ thể:**
  1. Mount `StaticFiles(directory="backend/static", name="static")` tại `/static` trong `backend/local_runner.py`.
  2. Tạo `backend/api/uploads.py`:
     - `POST /api/v1/uploads/image` (`multipart/form-data`): Kiểm tra đuôi file (`.jpg`, `.jpeg`, `.png`, `.webp`) và dung lượng ≤ 5MB, đặt tên UUID, lưu vào `backend/static/uploads/{category}/{ownerId}/{uuid}.{ext}` (`products`, `shops`, `campaigns`, `kyb`, `disputes`) và trả `{ url, fileName, sizeBytes }`.
     - `POST /api/v1/uploads/presigned-url`: Trả S3 Presigned PUT URL khi chạy `APP_ENV=aws` (fallback trả local upload endpoint khi `APP_ENV=local`).
  3. Cập nhật `backend/api/catalog_cart.py`:
     - `GET /api/v1/products`: Chỉ trả sản phẩm có `approval_status == "APPROVED"` và `shop.status == "ACTIVE"`, bổ sung đầy đủ `page` (mặc định 1), `pageSize` (mặc định 12), `search`, `shopId`, `categoryId`, `sortBy` (`newest` | `price_asc` | `price_desc`), trả kèm `pagination`.
     - `GET /api/v1/shops` & `GET /api/v1/shops/{shop_id}`: Trả đủ `logo_url`, `banner_url`, `address`, `productCount`, danh sách sản phẩm phân trang của Shop.
- **Nghiệm thu A2:** Viết unit test upload ảnh (file hợp lệ → 201, file sai định dạng/quá 5MB → 400) và test phân trang `GET /api/v1/products?page=1&pageSize=12`.

### Task A3: Backend Quy trình Shop đăng Sản phẩm, Sửa Gian hàng & Admin Kiểm duyệt Shop/Sản phẩm
- **Mục tiêu:** Khép kín luồng: Shop đăng ký mới → Admin duyệt Shop → Shop đăng sản phẩm kèm ảnh → Admin duyệt sản phẩm → Hiện lên Trang Khách.
- **Công việc cụ thể:**
  1. **Shop APIs (`backend/api/shops_ops.py`):**
     - Cập nhật `POST /api/v1/shops/{shop_id}/products`: Bắt buộc kiểm tra `active_user.shop_id == shop_id` (cách ly 3 Shop), lưu `image_url`, `gallery_urls`, `tiered_prices`, `moq`, `order_increment`, `vat_rate`, và set mặc định **`approval_status = "PENDING_REVIEW"`** (chưa hiện ra Trang Khách).
     - Thêm `PUT /api/v1/shops/{shop_id}/products/{sku_code}`: Sửa sản phẩm (nếu đang `REJECTED` → đổi lại `PENDING_REVIEW` để gửi duyệt lại) và `GET /api/v1/shops/{shop_id}/products` (phân trang 10 SP/trang, lọc theo `approval_status`).
     - Thêm `GET/PUT /api/v1/shops/{shop_id}/profile`: Chủ Shop tự cập nhật Logo, Banner, mô tả, địa chỉ kho, STK ngân hàng nhận đối soát.
  2. **Admin Approval APIs (`backend/api/admin.py`):**
     - Thêm `PATCH /api/v1/admin/shops/{shop_id}/review`: Admin duyệt Shop mới đăng ký (`PENDING_APPROVAL` → `ACTIVE` hoặc `REJECTED` kèm `reason`), tự động gọi `invalidate_products_cache()`.
     - Thêm `GET /api/v1/admin/products` (phân trang 10 SP/trang, lọc `PENDING_REVIEW` / `APPROVED` / `REJECTED`) và `PATCH /api/v1/admin/products/{sku_code}/review` (`APPROVE` hoặc `REJECT` kèm `rejection_reason`), tự động gọi `invalidate_products_cache()` để sản phẩm vừa duyệt hiện ngay trên Trang Khách.
- **Nghiệm thu A3:** Test E2E API: Shop đăng SKU mới → Trang Khách `GET /api/v1/products` chưa thấy → Admin bấm `APPROVE` → Trang Khách thấy ngay!

### Task A4: Bộ Component Trưng bày UI (Chuẩn Shopee × Lazada)
- **Mục tiêu:** Xây dựng bộ component UI dùng chung theo Mục 9 của `task_new.md` tại `frontend/src/components/ui/`:
  1. `ProductCard.tsx`: Ảnh `1:1` thật, tag Shop + tag Flash/Giá sỉ, tên `line-clamp-2`, giá cam `#EA580C`, nhãn `MOQ ≥ X`, nút `Thêm giỏ` gọn.
  2. `ShopCard.tsx`: Banner + Logo tròn + tên Shop + số sản phẩm + nút `Xem Gian Hàng →`.
  3. `PaginationBar.tsx`: Thanh phân trang `[< Trước] [1] [2] ... [Sau >]` + chọn `10 / 20 / 50` dòng cho bảng.
  4. `ImageUploader.tsx`: Kéo-thả / chọn ảnh từ máy, preview ảnh, xóa ảnh, gọi `POST /api/v1/uploads/image`.
  5. `EmptyState.tsx`, `SkeletonLoader.tsx`, `Footer.tsx` (Footer chuẩn sàn TMĐT OfficeHub B2B).

### Task A5: Frontend Trang Khách Công khai (`/`, `/catalog`, `/shops/:shopId`, `/products/:sku`) & Đăng ký Mở Shop (`/register-shop`)
- **Mục tiêu:** Khách chưa đăng nhập vào web xem được trọn vẹn 3 Shop & sản phẩm có ảnh thật, mượt như Shopee/Lazada.
- **Công việc cụ thể:**
  1. **Trang Chủ Khách (`/`):** Hero Banner + 2 Banner phụ + Dải Flash Sale (ảnh + đếm ngược + nút `Săn ngay`) + Khối **3 Shop Chính hãng** (`ShopCard`) + Lưới sản phẩm nổi bật (`12 SP/trang`, `PaginationBar`).
  2. **Trang Danh mục (`/catalog`):** Bộ lọc theo Shop, Danh mục, Sắp xếp giá/mới nhất, tìm kiếm AI Semantic Search, lưới `4 cột × 3 hàng` (`12 SP/trang`).
  3. **Trang Gian hàng từng Shop (`/shops/:shopId`):** Banner + Logo + Thông tin Shop + Voucher của Shop + Lưới sản phẩm riêng của Shop (`12 SP/trang`).
  4. **Trang Chi tiết Sản phẩm (`/products/:sku`):** Layout 2 cột `5:7` chuẩn Shopee — Ảnh chính + gallery thumbnail bên trái; Bảng giá sỉ 4 bậc, MOQ, VAT, bộ chọn số lượng `[-][qty][+]`, và **cặp nút `Thêm Vào Giỏ Hàng` (cam nhạt viền cam) + `Mua Ngay` (cam đặc)** bên phải (chưa login bấm vào gọi `requireAuthOrRun` bật **Login Popup** của Người B!), bên dưới là Đánh giá sao (phân trang) & Sản phẩm mua kèm.
  5. **Trang Đăng ký Mở Shop (`/register-shop`):** Form thông tin Shop + `ImageUploader` (Logo, Banner, GPKD) → gửi duyệt sang Admin.

### Task A6: Frontend Portal Shop (Sản phẩm, Tồn kho, Cấu hình Shop) & Portal Admin (Duyệt Shop & Duyệt Sản phẩm)
- **Mục tiêu:** Hoàn thiện toàn bộ giao diện quản lý hàng hóa & kiểm duyệt hai chiều Shop ↔ Admin.
- **Công việc cụ thể:**
  1. **`/seller/products` & `/seller/inventory`:** Bảng sản phẩm phân trang `10 SP/trang`, tab lọc trạng thái duyệt (`APPROVED`, `PENDING_REVIEW`, `REJECTED` kèm lý do từ chối), Modal `+ Thêm / Sửa sản phẩm` tích hợp `ImageUploader` (1 ảnh bìa + 4 ảnh phụ) & bảng giá sỉ 4 bậc, cập nhật tồn kho nhanh.
  2. **`/seller/profile`:** Form cập nhật Logo, Banner, mô tả Shop, kho hàng, STK ngân hàng nhận đối soát.
  3. **`/admin/shops`:** Tab `Chờ duyệt (PENDING_APPROVAL)`, `Hoạt động (ACTIVE)`, `Tạm khóa (SUSPENDED)`, `Từ chối (REJECTED)` (phân trang `10/trang`); nút `Xem hồ sơ & GPKD`, `Duyệt mở Shop`, `Từ chối` (dùng `ConfirmReasonModal` của B), `Khóa / Mở khóa Shop`.
  4. **`/admin/product-approvals`:** Tab `Chờ duyệt (PENDING_REVIEW)`, `Đã duyệt`, `Từ chối` (phân trang `10/trang`); xem ảnh lớn, bảng giá, nút `Duyệt đăng bán`, `Từ chối (nhập lý do)`, `Duyệt hàng loạt`.

---

## 3. Checklist Nghiệm thu của Thành viên A (40%)
- [ ] Cố định 1 cổng `localhost:3000` (đã xóa `vite.config.js`), ảnh tải mượt qua `/static/uploads/...`.
- [ ] Đủ ảnh thật cho 3 Shop (Logo + Banner), 12–15 SKU (ảnh bìa + gallery) và Banner Trang chủ/Flash Sale.
- [ ] Upload ảnh kiểm tra định dạng/dung lượng hoạt động ở Local và có nhánh AWS S3 Presigned URL.
- [ ] Luồng liên kết hoạt động 100%: Đăng ký Shop → Admin duyệt Shop → Shop đăng SP kèm ảnh → Admin duyệt SP → Hiện ngay trên Trang Khách (`12 SP/trang`).
- [ ] Trên Trang Khách chưa đăng nhập: lướt xem 3 Shop & chi tiết SP bình thường; bấm `Thêm vào giỏ` / `Mua ngay` tự bật **Login Popup** của Người B.
- [ ] `pytest tests/unit/ -v` và `cd frontend; & npm.cmd run build` đạt **0 lỗi**.
