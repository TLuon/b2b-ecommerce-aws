# Kế hoạch Khắc phục Đồng bộ & Hoàn thiện Tích hợp A ↔ B (Nhánh `dev`)

> **Trạng thái:** ✅ **HOÀN THÀNH** *(Đã hoàn thành toàn bộ Phase 1 → 5: thống nhất DB/Seed/Schema, nối thông C1–C4 & 6 API còn thiếu, ghép Frontend A+B vào `App.tsx`, đồng bộ `aws/template.yaml` + `template-person-a.yaml`, và xác minh qua toàn bộ test/build)*  
> **Tài liệu tham chiếu:** [bao-cao-tong-hop-thieu-sot-va-dong-bo.md](file:///c:/Users/ADMIN/OneDrive/Desktop/b2b-ecommerce-aws/v.docs/bug_dev/bao-cao-tong-hop-thieu-sot-va-dong-bo.md)

---

## Phase 1: Thống nhất Database, Seed & Schema dùng chung (Backend Core)
**Mục tiêu:** Xóa bỏ tình trạng A dùng RAM dict (`backend.common.db`) còn B dùng SQLite/DynamoDB (`backend.database.client`), đảm bảo mọi dữ liệu (Công ty, Shop, Sản phẩm, Ví, Đơn hàng, Settlement) đọc/ghi trên **1 nguồn duy nhất**.

1. **Thống nhất lớp truy cập DB (`backend/common/db.py` & `backend/database/client.py`):**
   - Nối `backend/common/db.py` (adapter của A) đọc/ghi trực tiếp vào `backend.database.client.get_db()` (`LocalSQLiteClient` ở local và `DynamoDBClient` khi `IS_LOCAL=false`), thay vì giữ `local_db` tách riêng trong RAM.
   - Đảm bảo các hàm `get_item`, `put_item`, `update_item`, `query`, `scan`, `delete_item` tương thích 100% với cả code A và code B.
2. **Hợp nhất Seed (`backend/database/seed.py` & `backend/database/seed_person_a.py`):**
   - Gộp dữ liệu seed của A và B vào cùng 1 DB đích, tránh ghi đè lẫn nhau.
   - Chuẩn hóa các trường dùng chung trên 3 bảng hay bị lệch:
     - `B2B_Companies`: đảm bảo có `company_name` (chuẩn B) và `name` (nếu A cần).
     - `Shops`: đảm bảo có `shop_name` (chuẩn B) và `name` (nếu A cần).
     - `Shop_Settlements`: chuẩn hóa `backend/api/shops_ops.py:deliver_shipment` ghi đủ `gross_amount`, `commission_amount`, `dispute_deduction: 0`, `net_payout`, `version: 1` khớp với `backend/api/admin.py` và `backend/api/reviews_tickets.py`.
3. **Gate kiểm tra Phase 1:**
   - Chạy `.\.venv\Scripts\python.exe -m pytest tests/unit/ -v` — toàn bộ 63 tests hiện tại phải **PASS** trên cùng 1 DB thống nhất.

---

## Phase 2: Thông mạch 4 Hợp đồng Backend A ↔ B (Contracts C1–C4) & API còn thiếu
**Mục tiêu:** Khi Người A chạy Checkout/Saga/Catalog, các module của Người B tự động chạy theo đúng hợp đồng thiết kế, và ngược lại.

1. **Contract C1 — Vouchers (`apply_vouchers_contract`):**
   - Nối `apply_vouchers_contract` vào `backend/common/pricing.py`, `backend/api/catalog_cart.py:price_cart()`, `backend/api/orders.py:checkout_order()`, `backend/api/purchase_requests.py`, và `backend/saga/t0_validate_order.py`.
2. **Contract C2 — Ví B2B & Loyalty (`debit_wallet_contract`, `refund_wallet_contract`):**
   - Cập nhật `backend/saga/t3_process_payment.py` và `backend/saga/c3_refund_or_unlock.py` gọi qua `contracts.py` khi thanh toán/hoàn tiền bằng ví B2B (thay vì tự sửa dict `Customer_Wallets`).
3. **Contract C3 — EventBridge (`officehub.order.confirmed`):**
   - Cập nhật `backend/saga/orchestrator.py:_default_eventbridge_publisher()` gọi `backend.common.contracts.publish_event("officehub.order.confirmed", ...)` tại bước Saga T5 để kích hoạt `handle_order_confirmed` (cộng điểm Loyalty, ghi CDP `PURCHASE`, đẩy `parquet_orders` cho Athena).
4. **Contract C4 — Tender, Chaos & Catalog Cache:**
   - Đăng ký `register_tender_order_handler(...)` nối `award_tender` của B sang luồng tạo đơn/Saga của A.
   - Cập nhật `backend/api/orders.py`, `purchase_requests.py`, `orchestrator.py` đọc `get_fault_injection()` từ `contracts.py` thay cho `FAULT_INJECTION_STATE`.
   - Cập nhật `backend/api/catalog_cart.py:list_products()` dùng `get_or_set_products_cache()` để đồng bộ vô hiệu hóa cache khi Admin khóa shop.
5. **Sửa Route Shadowing & Bổ sung 6 Endpoint còn thiếu (`04-api-spec.md`):**
   - Sửa `GET /api/v1/admin/demo/fault-injection` trong `backend/local_runner.py` trả về đủ `{ mode, availableModes, faults }` và kiểm tra quyền `PLATFORM_ADMIN` như `backend/api/admin.py`.
   - Bổ sung 6 endpoint còn thiếu của Người A: `POST /api/v1/companies/kyb`, `POST /api/v1/companies/{id}/users`, `POST /api/v1/shops`, `PUT /api/v1/shops/{shopId}/inventory/{sku}`, `POST /api/v1/shops/{shopId}/products`, `POST /api/v1/webhooks/payment`.
6. **Gate kiểm tra Phase 2:**
   - Viết thêm test liên thông A ↔ B (Checkout A dùng Voucher + Ví B → Saga T5 bắn C3 → Athena thấy doanh thu + Loyalty tăng; Admin B bật Chaos → Saga A rollback; Admin B khóa shop → Catalog A ẩn sản phẩm) và chạy `pytest tests/unit/ -v` đạt **100% PASS**.

---

## Phase 3: Ghép Frontend A + B & Nối thông API Frontend ↔ Backend
**Mục tiêu:** Đưa toàn bộ màn hình của Người A và Người B vào chung 1 ứng dụng React tại `frontend/src/App.tsx`, bỏ các state giả lập và sửa sạch lỗi lệch API/Proxy.

1. **Sửa Proxy & Lệch Payload:**
   - Thêm proxy `'/health': 'http://localhost:8000'` vào `frontend/vite.config.ts`.
   - Sửa `frontend/src/pages/admin/AdminCloudOpsPage.tsx` (dòng 94–101) đọc đúng `res.orderStatus` và `s.step_name` / `s.seq` từ `GET /api/v1/sagas/{order_id}/trace`.
   - Đảm bảo `AdminOperationsPage.tsx` hiển thị đúng `company_name` / `shop_name` sau khi chuẩn hóa ở Phase 1.
2. **Mount toàn bộ trang của Người A vào `frontend/src/App.tsx`:**
   - Gắn các route của A (`/catalog`, `/storefront`, `/products/:sku`, `/cart`, `/checkout`, `/purchase-requests`, `/seller/orders`) vào `App.tsx` bên trong `AppShell` (chuyển dần sang dùng chung `authStore` / `X-Demo-User` và `httpClient` hoặc giữ wrapper tương thích).
   - Cập nhật thanh điều hướng trong `frontend/src/components/layout/AppShell.tsx` để người dùng bấm qua lại mượt mà giữa toàn bộ trang của A và B.
3. **Hợp nhất Giỏ hàng (`cartStore.ts`) & Gắn các API còn thiếu:**
   - Biến badge Giỏ hàng trên `AppShell.tsx` thành link tới `/cart`, nối `useCartStore` với `POST /api/v1/carts/price`, `POST /api/v1/vouchers/preview`, `POST /api/v1/orders/checkout`, `POST /api/v1/wallet/pay`, và `POST /api/v1/purchase-requests`.
   - Gắn `POST /api/v1/analytics/events` (tracking hành vi xem/thêm giỏ/mua) và nút Reset Demo (`POST /api/v1/admin/demo/reset`) vào giao diện phù hợp.
   - Dọn dẹp các file entry cũ bị trùng của A (`main.jsx`, `App.jsx`, `vite.config.js`, `Navbar.jsx`) sau khi đã chuyển xong sang `App.tsx` + `AppShell.tsx`.
4. **Gate kiểm tra Phase 3:**
   - Chạy `cd frontend; & npm.cmd run build` (`tsc --noEmit && vite build`) đạt **0 lỗi**.
   - Chạy thực tế Backend (`uvicorn`) + Frontend (`npm.cmd run dev`) kiểm tra không có lỗi 404/422/500 trên Network tab khi đi qua toàn bộ luồng A + B.

---

## Phase 4: Đồng bộ Hạ tầng AWS Cloud (`aws/template.yaml`)
**Mục tiêu:** Hoàn thiện file SAM template duy nhất để deploy được cả phần A và phần B lên AWS.

1. **Bổ sung phần `# === PERSON A RESOURCES (RESERVED) ===` trong `aws/template.yaml`:**
   - Khai báo 12 bảng DynamoDB của Người A.
   - Khai báo Step Functions `CheckoutSaga` trỏ tới `aws/statemachine/checkout_saga.asl.json`, 9 Lambda Saga (`T0`–`T5`, `C1`–`C3`), và SQS DLQ.
2. **Khai báo API Gateway + Lambda Handlers:**
   - Thêm AWS::Serverless::HttpApi / Api và Lambda functions cho các nhóm API REST của A và B (hoặc FastAPI Mangum adapter) để deploy được đầy đủ lên AWS.
3. **Gate kiểm tra Phase 4:**
   - Kiểm tra hợp lệ `aws/template.yaml` qua `tests/unit/test_aws_infra.py` (và `sam validate` nếu máy có SAM CLI).

---

## Phase 5: Tổng kiểm thử cuối & Chốt bàn giao `dev` → `main`
**Mục tiêu:** Xác nhận toàn bộ hệ thống A + B hoạt động ổn định trước khi merge vào `main`.

1. Chạy lại toàn bộ test suite:
   - `.\.venv\Scripts\python.exe -m pytest tests/unit/ -v`
   - `.\.venv\Scripts\python.exe tests\load\run_local_flash_load.py`
   - `.\.venv\Scripts\python.exe tests\load\run_scenarios_1_2_4.py`
   - `cd frontend; & npm.cmd run build`
2. Cập nhật trạng thái hoàn thành trong `v.docs/bug_dev/bao-cao-tong-hop-thieu-sot-va-dong-bo.md` và `plan-fix-dong-bo.md`, commit lên `dev` và tạo PR merge vào `main`.
