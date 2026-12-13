# Tài liệu Bàn giao Tích hợp A ↔ B (Integration Handover) — OfficeHub B2B Enterprise

> **Phạm vi bàn giao:** Toàn bộ phần việc của **Thành viên B (Advanced E-Commerce & Big Data/AI Cloud Lead)** từ Giai đoạn **B0 → B6** đã hoàn thiện, kiểm thử độc lập và sẵn sàng ghép nhánh với **Thành viên A (Core E-Commerce & Order Orchestration Lead)**.

---

## 1. Hợp đồng tích hợp A ↔ B (Contracts C1–C4)

Mọi giao tiếp giữa module của **Người A** và **Người B** đi qua `backend/common/contracts.py` để đảm bảo chạy đồng bộ cả ở Local FastAPI lẫn AWS SAM/EventBridge:

| Contract | Chiều gọi | Hàm / Event trong `backend/common/contracts.py` | Triển khai thực tế của Người B |
| :--- | :--- | :--- | :--- |
| **C1 (Vouchers)** | A → B (Checkout) | `apply_vouchers_contract(VoucherApplyRequest)` | `backend/api/vouchers.py` (`apply_vouchers`), tự động đăng ký qua `wire_phase_b1_contracts()` trong `backend/local_runner.py`. |
| **C2 (Wallet & Loyalty)** | A ↔ B (Thanh toán & Hoàn tiền) | `debit_wallet_contract(WalletDebitRequest)`<br>`refund_wallet_contract(WalletRefundRequest)`<br>`credit_loyalty_points_contract(company_id, order_id, total_amount)` | `backend/api/wallet.py`, trừ/hoàn ví B2B (`B2B_Companies.wallet_balance`) và cộng điểm thưởng (`loyalty_points`, `loyalty_tier`), ghi `B2B_WalletTransactions`. |
| **C3 (Order Event)** | A → B (EventBridge) | `publish_event("officehub.order.confirmed", OrderConfirmedEvent(...).model_dump())` | `backend/api/event_handlers.py` (`handle_order_confirmed`), đăng ký qua `wire_phase_b4_event_handlers()`: cộng điểm loyalty, ghi `B2B_AnalyticsMetrics`, và phát `POST /api/v1/webhooks` nếu có endpoint. |
| **C4 (Tender, Chaos, Cache)** | B ↔ A | `create_order_from_tender_contract(TenderAwardOrderRequest)`<br>`get_fault_injection()` / `set_fault_injection(mode)`<br>`get_or_set_products_cache()` / `invalidate_products_cache()` | `create_order_from_tender_contract` mặc định tạo đơn vào `B2B_Orders`; Người A có thể gọi `register_tender_order_handler(...)` để nối vào Saga Checkout. Chaos `FAULT_INJECT` điều khiển lỗi mô phỏng (`PAYMENT_500`, `INVENTORY_TIMEOUT`, `NONE`). |

---

## 2. Điểm gắn kết dành cho Thành viên A (Mounting Points)

Người B **không sửa** các vùng dành riêng cho Người A (`backend/saga/`, `aws/statemachine/`, `frontend/src/components/core/`). Khi ghép nhánh, Người A chỉ cần gắn code vào các điểm đã chừa sẵn:

1. **Backend Routers (`backend/local_runner.py`)**:
   - Tìm dòng `# === PERSON A ROUTERS (Person A mounts routers here) ===` trong `create_app()` để `app.include_router(...)` các router Auth, Catalog, Cart, Checkout/Saga, và Orders của Người A.
   - Các router Người B đã gắn sẵn: `wallet`, `vouchers`, `flash_sales`, `rfq`, `post_sale`, `ai_chat`, `ai_copilot`, `analytics`, `webhooks`, `admin_ops`.
2. **AWS Infrastructure (`aws/template.yaml`)**:
   - Người B đã khai báo các bảng DynamoDB (`B2B_*`), `OfficeHubEventBus`, các Lambda API/Event/Chaos, và CloudWatch Alarm.
   - Người A bổ sung Step Functions State Machine vào `aws/statemachine/` và gắn vào `aws/template.yaml`.
3. **Frontend Routes & Components (`frontend/src/App.tsx` & `frontend/src/components/core/`)**:
   - Trong `frontend/src/App.tsx`, tìm comment `{/* === PERSON A ROUTES === */}` để gắn các trang của Người A (Login, Catalog/Cart, Checkout, Orders).
   - Đặt các component core của Người A vào `frontend/src/components/core/`.
   - Các route của Người B đã hoạt động:
     - `/` — `FlashSaleHomePage` + `ChatDrawer`
     - `/wallet` — `WalletVoucherPage`
     - `/tenders` — `RfqTenderPage`
     - `/post-sale` — `PostSalePage`
     - `/seller` — `SellerCopilotPage`
     - `/admin/operations` — `AdminOperationsPage`
     - `/admin/cloud-ops` — `AdminCloudOpsPage`

---

## 3. Lệnh chạy Local & Kiểm thử (Commands)

Chạy từ thư mục gốc `b2b-ecommerce-aws` (Windows PowerShell 5.1):

- **Khởi động Backend Local (FastAPI + SQLite + Memory Cache + Seed):**
  ```powershell
  .\.venv\Scripts\uvicorn.exe backend.local_runner:app --reload --port 8000
  ```
- **Khởi động Frontend Dev Server (React + Vite):**
  ```powershell
  cd frontend; & npm.cmd run dev
  ```
- **Build kiểm tra TypeScript & Vite Bundle:**
  ```powershell
  cd frontend; & npm.cmd run build
  ```
- **Chạy toàn bộ Unit & E2E Tests (Người B):**
  ```powershell
  .\.venv\Scripts\pytest.exe tests/unit/ -v
  ```
- **Chạy Load Test Flash Sale 100 concurrent requests (`TC-17`):**
  ```powershell
  .\.venv\Scripts\python.exe tests\load\run_local_flash_load.py
  ```
- **Chạy k6 Load Test (khi máy có cài `k6`):**
  ```powershell
  k6 run tests/load/test_flash_sale.js
  ```

---

## 4. Kịch bản Demo 5 bước phần việc Người B (Demo Script)

1. **Bước 1 — Flash Sale & AI Chatbot (`/`):**
   - Xem chiến dịch `FLASH-GOLD-01` (quỹ 10 suất, giá flash `890,000đ`), bấm **Claim Flash Sale** để kiểm chứng trừ kho atomic.
   - Mở **ChatDrawer** góc màn hình, hỏi thông tin sản phẩm/chính sách B2B để xem RAG AI trả lời theo dữ liệu seed.
2. **Bước 2 — Ví B2B, Điểm Loyalty & Voucher (`/wallet`):**
   - Kiểm tra số dư ví doanh nghiệp, hạng Loyalty (`GOLD`), lịch sử giao dịch và áp dụng voucher (`B2B10`, `VIP500K`).
3. **Bước 3 — Đấu thầu ngược RFQ (`/tenders`):**
   - Tạo hoặc mở phiên RFQ đang mở, xem báo giá từ các nhà cung cấp, bấm **Award Quote** để trao thầu và tự động sinh đơn B2B (Contract C4).
4. **Bước 4 — Hậu mãi & Seller Copilot (`/post-sale`, `/seller`):**
   - Tại `/post-sale`: tạo yêu cầu đổi trả RMA và đánh giá sản phẩm.
   - Tại `/seller`: xem Seller AI Copilot phân tích xu hướng bán hàng và gợi ý tối ưu tồn kho/giá.
5. **Bước 5 — Vận hành Admin & Cloud Ops / Chaos (`/admin/operations`, `/admin/cloud-ops`):**
   - Tại `/admin/operations`: duyệt hồ sơ **KYB** (`PENDING` → `APPROVED`), mở khóa doanh nghiệp ngay lập tức.
   - Tại `/admin/cloud-ops`: xem biểu đồ doanh thu/analytics, quản lý **Webhook** nhận event `officehub.order.confirmed` (Contract C3), và bật thử **Chaos `FAULT_INJECT`** (`PAYMENT_500`) để chứng minh khả năng kiểm thử lỗi hệ thống.
