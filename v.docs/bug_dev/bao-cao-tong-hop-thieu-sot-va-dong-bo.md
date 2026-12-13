# Báo cáo Rà soát Đồng bộ, Thiếu sót & Kết nối Frontend–Backend (Nhánh `dev`)

> **Ngày kiểm tra:** 2026-12-13 | **Phạm vi:** Toàn bộ nhánh `dev` sau khi ghép `feat/person-a` + `feat/person-b`  
> **Trạng thái hiện tại:** Unit test nội bộ từng phần chạy xanh (`63 passed` trong `pytest`, `tsc --noEmit && vite build` đạt `0 lỗi`), **NHƯNG hệ thống A và B hiện đang chạy như hai phần tách biệt bên trong cùng một repo**, chưa thông mạch dữ liệu, hợp đồng backend, giao diện frontend và hạ tầng AWS Cloud.

---

## 1. Đánh giá mức độ hoàn thành theo nhiệm vụ được chia

### 1.1. Thành viên A (`v.docs/plan/09-task-assignment-person-a.md`)
- **Đã hoàn thành (Local FastAPI + In-Memory Saga):**
  - 4 router (`backend/api/catalog_cart.py`, `orders.py`, `purchase_requests.py`, `shops_ops.py`) đáp ứng các luồng chính: 4-tier pricing (`backend/common/pricing.py`), MOQ (`backend/common/moq.py`), Idempotency (`backend/common/idempotency.py`), VietQR (`backend/common/vietqr.py`), PR Approval Workflow, Shipments & Notifications (**TC-01 → TC-11**).
  - Saga Orchestrator local (`backend/saga/orchestrator.py`, `t0_validate_order.py` → `t5_confirm_notify.py`, `c1_cancel_order.py` → `c3_refund_or_unlock.py`, `RECOVERY_DLQ`) và file State Machine ASL (`aws/statemachine/checkout_saga.asl.json`).
  - 7 trang UI React (`.jsx`) + `SagaTracePanel.jsx` + `api.js` + `useAppStore.js`.
  - 12 unit/saga tests (`tests/unit/test_api.py`, `tests/unit/test_saga.py`) và script load test (`tests/load/test_concurrency.js`, `run_scenarios_1_2_4.py`).
- **Còn thiếu / Chưa hoàn thiện:**
  1. **AWS Cloud IaC (`aws/template.yaml`):** Vẫn chỉ là comment `# === PERSON A RESOURCES (RESERVED) ===` (dòng 527–536). Chưa khai báo 12 bảng DynamoDB của A, Step Functions `CheckoutSaga`, 9 Saga Lambda, SQS DLQ và API Gateway Lambda handlers.
  2. **Adapter AWS DynamoDB thật (`backend/common/db.py`):** Hàm `get_db()` (dòng 352–357) luôn trả về `local_db` (`LocalDynamoDBStore` trong RAM), chưa nối `boto3` khi `IS_LOCAL=false`.
  3. **6 endpoint trong `v.docs/plan/04-api-spec.md` chưa có trong `backend/api/*.py`:**
     - `POST /companies/kyb`
     - `POST /companies/{id}/users`
     - `POST /shops`
     - `PUT /shops/{shopId}/inventory/{sku}`
     - `POST /shops/{shopId}/products`
     - `POST /webhooks/payment`

### 1.2. Thành viên B (`v.docs/plan/10-task-assignment-person-b.md`)
- **Đã hoàn thành (B0 → B6):**
  - Dual-Mode DB/Cache (`backend/database/client.py`, `redis_client.py`, `tables.py`, `seed.py`), atomic Lua claim cho Flash Sale.
  - 9 router API (`vouchers`, `wallet`, `flash_sales`, `tenders`, `chat`, `reviews_tickets`, `ai_copilot`, `analytics`, `admin`) + EventBridge subscriber (`event_handlers.py`) + Contract layer (`backend/common/contracts.py`).
  - Hạ tầng AWS trong `aws/template.yaml` (11 bảng DynamoDB `B2B_*`, KMS, Secrets Manager, `OfficeHubEventBus`, SNS, `OrderConfirmedSubscriberFunction`, S3 Data Lake + Athena + Glue, WAFv2, CloudWatch Dashboard).
  - 8 màn hình React TypeScript (`.tsx`), 51 unit/E2E tests và bộ load test `TC-17` (`tests/load/test_flash_sale.js`, `run_local_flash_load.py`).
- **Còn thiếu / Chưa hoàn thiện:**
  1. **API Gateway + Lambda cho REST API trong `aws/template.yaml`:** Template mới khai báo Lambda cho `OrderConfirmedSubscriberFunction` (EventBridge), chưa khai báo API Gateway & Lambda handler cho các REST endpoints của B (và A) để deploy full-stack lên AWS.

---

## 2. Mất đồng bộ giữa Người A ↔ Người B (Backend & AWS)

| STT | Hạng mục mất đồng bộ | Hiện trạng thực tế trên nhánh `dev` | Hệ quả |
| :--- | :--- | :--- | :--- |
| **1** | **2 Database tách rời hoàn toàn** | **Người A** dùng `backend.common.db.get_db()` (RAM dict `LocalDynamoDBStore`, seed bởi `seed_person_a.py`). **Người B** dùng `backend.database.client.get_db()` (SQLite `local_officehub.db` / DynamoDB, seed bởi `seed.py`). | Mọi thay đổi ở B (duyệt KYB, khóa shop, trừ/hoàn ví, tạo đơn Tender) **không nhìn thấy** bên A, và đơn hàng/thanh toán của A **không có** bên B. |
| **2** | **Contract C1 (Voucher) chưa được A gọi** | `wire_phase_b1_contracts()` đã gắn `apply_vouchers`, nhưng `pricing.py`, `catalog_cart.py`, `orders.py`, `purchase_requests.py`, `t0_validate_order.py` của A không truyền `voucher_hook` và không gọi `apply_vouchers_contract`. | Khi checkout bên A, giảm giá voucher luôn bằng `0`. |
| **3** | **Contract C2 (Wallet & Loyalty) chưa được A gọi** | `t3_process_payment.py` và `c3_refund_or_unlock.py` tự sửa bảng `Customer_Wallets` trong RAM của A thay vì gọi `debit_wallet_contract` / `refund_wallet_contract`. | Ví B2B bên B (`/wallet`) không bị trừ/hoàn tiền khi checkout hoặc rollback Saga bên A. |
| **4** | **Contract C3 (`officehub.order.confirmed`) chưa được A phát** | `backend/saga/orchestrator.py:_default_eventbridge_publisher()` chỉ append vào list `EVENTBRIDGE_OUTBOX` trong RAM, không gọi `backend.common.contracts.publish_event("officehub.order.confirmed", ...)`. | `handle_order_confirmed` của B không bao giờ chạy: không cộng điểm Loyalty, không ghi CDP `PURCHASE`, không đẩy vào `parquet_orders` cho Athena. |
| **5** | **Contract C4 (Tender Award) chưa nối sang Saga A** | `register_tender_order_handler` trong `contracts.py` chưa được A đăng ký ở đâu cả. | Khi trao thầu ở `/tenders`, B rơi về stub tự tạo `O-TND-...` vào SQLite, bỏ qua Saga của A. |
| **6** | **Contract C4 (Chaos `FAULT_INJECT`) dùng 2 nguồn khác nhau** | B lưu mode vào `System_Config` (SQLite) qua `set_fault_injection()`, còn A đọc dict `FAULT_INJECTION_STATE` trong `backend/common/runtime_state.py`. | Bật Chaos bên `/admin/cloud-ops` không gây lỗi cho Saga bên A. |
| **7** | **Contract C4 (Catalog Cache) chưa được A gọi** | `catalog_cart.py:list_products()` (`GET /api/v1/products`) không gọi `get_or_set_products_cache()`. | Khi Admin khóa shop bên B gọi `invalidate_products_cache()`, cache của A không liên quan. |
| **8** | **Lệch schema bảng dùng chung (`B2B_Companies`, `Shops`, `Shop_Settlements`)** | - `seed_person_a.py` dùng key `name`, trong khi `AdminOperationsPage.tsx` đọc `company_name` và `shop_name`.<br>- `shops_ops.py` (A) ghi `Shop_Settlements` với `gross_total`, `commission_fee` (thiếu `dispute_deduction`, `version`), trong khi `admin.py` & `reviews_tickets.py` (B) đọc `gross_amount`, `commission_amount`, `dispute_deduction`, `version`. | Trang Admin của B hiển thị `undefined` tên công ty/shop nếu đọc item của A, và payout/hoàn tiền tranh chấp có nguy cơ lỗi nếu đọc bản ghi settlement của A. |

---

## 3. Hiện trạng kết nối Frontend ↔ Backend & Thiếu sót UI

### 3.1. Frontend đang bị "chia đôi" — Toàn bộ trang của Người A bị bỏ rơi (Orphaned)
- `frontend/index.html` nạp `src/main.tsx` → `src/App.tsx`.
- `src/App.tsx` **chỉ gắn 7 route của Người B** (`/`, `/wallet`, `/tenders`, `/post-sale`, `/seller`, `/admin/operations`, `/admin/cloud-ops`) và dòng 25 mới chỉ để comment `{/* === PERSON A ROUTES === */}`.
- **Toàn bộ code Frontend của Người A chưa hề chạy trong app hiện tại:**
  - `src/main.jsx`, `src/App.jsx`, `src/components/layout/Navbar.jsx`, `src/components/core/SagaTracePanel.jsx`, `src/services/api.js`, `src/stores/useAppStore.js`
  - `CatalogPage.jsx`, `StorefrontPage.jsx`, `ProductDetailPage.jsx`, `CartPage.jsx`, `CheckoutPage.jsx`, `PRInboxPage.jsx`, `SellerPortalPage.jsx`
- **Hệ quả:** Toàn bộ ~21 API của Người A (sản phẩm, giỏ hàng, tính giá 4 tầng, PR approval, checkout Saga, VietQR, shipments, notifications) **chưa được bất kỳ màn hình nào đang hoạt động gọi tới**.

### 3.2. Tính năng dùng State cục bộ / Mock chưa gọi Backend API
1. **Giỏ hàng chung (`frontend/src/stores/cartStore.ts` — `useCartStore`):**
   - `FlashSaleHomePage.tsx` (Claim Flash Sale, AI Search, Cross-Shop Bundles, CDP For You) và `CopilotWidget.tsx` (1-click Add) đều đẩy sản phẩm vào `useCartStore` trong RAM.
   - Thanh header trong `AppShell.tsx` chỉ hiển thị số lượng bằng `<div>` tĩnh (`Giỏ (X SKU / Y sp)`), không bấm vào trang Giỏ hàng được, không gọi `POST /api/v1/carts/price` hay `POST /api/v1/orders/checkout`, và không liên thông với `useAppStore.js` của A.
2. **Saga Inspector (`frontend/src/pages/admin/AdminCloudOpsPage.tsx`):**
   - Khởi tạo bằng `SAMPLE_HAPPY_STEPS` cứng và có 2 nút giả lập tại client (`Mẫu Xanh`, `Mẫu Bù Trừ`) bên cạnh nút gọi API thật `Truy Vết Đơn`.

### 3.3. 5 lỗi lệch API / Proxy / Payload cần sửa ngay
1. **Thiếu proxy `/health` trong `frontend/vite.config.ts`:** `ecosystemApi.ts:getHealth()` gọi `/health`, nhưng `vite.config.ts` chỉ proxy `/api` → `http://localhost:8000`. Khi chạy `npm run dev` (port 3000), `/health` không tới được backend.
2. **Route shadowing tại `GET /api/v1/admin/demo/fault-injection`:** `backend/local_runner.py` (dòng 188) đăng ký route `GET` trước `admin_router` (dòng 246), trả về `{ faults, mode, faultInject }` và che mất `backend/api/admin.py:api_admin_get_fault_injection` vốn trả `{ mode, availableModes }` mà `ecosystemApi.adminGetFaultInjection` cần (và bỏ qua check quyền `PLATFORM_ADMIN`).
3. **Lệch payload `GET /api/v1/sagas/{order_id}/trace`:**
   - `orders.py` (A) trả `{ orderId, sagaId, orderStatus, steps, stepCount }` và mỗi step có `{ seq, step_name, status }`.
   - `AdminCloudOpsPage.tsx` (B, dòng 94–101) lại đọc `res.status` (`undefined`) và `s.step` (`undefined` → rơi về `S0`, `S1`...).
4. **Danh sách API Backend chưa có Frontend gọi:**
   - Toàn bộ các API của Người A (do trang `.jsx` chưa được mount vào `App.tsx`).
   - Phía Người B: `GET /health`, `GET /api/v1/meta/tables`, `POST /api/v1/vouchers/preview`, `POST /api/v1/wallet/pay`, `POST /api/v1/analytics/events`, `PATCH /api/v1/chat/conversations/{id}/read` (ChatDrawer đang dùng `?mark_read=true` trên `GET messages`).

---

## 4. Kế hoạch hành động đề xuất để thông mạch toàn bộ (4 bước)

1. **Bước 1 — Thống nhất Database & Schema (`backend/`):**
   - Chuyển các module của Người A từ `backend.common.db` sang dùng chung `backend.database.client.get_db()` (SQLite/DynamoDB) và thống nhất `seed.py` (chuẩn hóa field `company_name`, `shop_name`, `gross_amount`, `commission_amount`, `dispute_deduction`, `version` trên `Shop_Settlements`).
2. **Bước 2 — Nối 4 Contract C1–C4 trong Saga & API của A (`backend/saga/` & `backend/api/`):**
   - Truyền/gọi `apply_vouchers_contract` (C1) khi tính giá & checkout; gọi `debit_wallet_contract` / `refund_wallet_contract` (C2) trong T3/C3; gọi `publish_event("officehub.order.confirmed", ...)` (C3) trong T5; đăng ký `register_tender_order_handler` (C4) cho luồng award RFQ; đọc chung `get_fault_injection()` (C4) và `get_or_set_products_cache()` (C4).
3. **Bước 3 — Ghép Frontend A + B trong `frontend/src/App.tsx` & sửa 3 lỗi lệch payload:**
   - Mount các trang của Người A (`/catalog`, `/storefront`, `/products/:sku`, `/cart`, `/checkout`, `/purchase-requests`, `/seller/orders`) vào `App.tsx` dưới `AppShell`.
   - Hợp nhất `useCartStore` với `POST /api/v1/carts/price` + `POST /api/v1/orders/checkout` + `POST /api/v1/vouchers/preview` + `POST /api/v1/wallet/pay`.
   - Sửa proxy `/health` trong `vite.config.ts`, sửa `AdminCloudOpsPage.tsx` đọc đúng `orderStatus` / `step_name`, và hợp nhất `availableModes` vào `GET /api/v1/admin/demo/fault-injection` trong `local_runner.py`.
4. **Bước 4 — Hoàn thiện `aws/template.yaml` cho deploy chung:**
   - Bổ sung 12 bảng DynamoDB, Step Functions `CheckoutSaga`, SQS DLQ, và API Gateway + Lambda handlers vào `aws/template.yaml` để sẵn sàng deploy lên AWS Cloud.
