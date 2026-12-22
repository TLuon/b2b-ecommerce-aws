# E2E Browser Test Suite — 4 Khu Vực (Tuần 4)

Bộ test sử dụng **Pytest + Playwright (Headless Chromium)** kiểm thử trực tiếp toàn bộ luồng giao diện người dùng (UI) kết nối thật với Backend FastAPI (`http://localhost:8000`) và Frontend Vite (`http://localhost:3000`).

## Danh sách 5 kịch bản trong `test_4_portals_e2e.py`

| Test Case | Khu vực kiểm thử | Nội dung kiểm chứng |
| :--- | :--- | :--- |
| `test_e2e_01_guest_public_portal` | **Khu vực 1: Trang Khách (Guest)** | Trang chủ `/`, 3 shop, 8 sản phẩm, ảnh WebP, 1 footer; lọc/tìm kiếm `/catalog`; storefront `/shops/SHOP-ANPHAT`; chi tiết SKU `/products/A4-DD70`; bật `LoginModal` khi Guest đặt mua/chat; form `/register` & `/register-shop`. |
| `test_e2e_02_buyer_portal` | **Khu vực 2: Portal Khách hàng (Buyer)** | Đăng nhập qua `LoginModal`, giỏ hàng `/cart`, thanh toán `VIETQR` (Vietcombank `9344566957`), nạp tiền Ví `/wallet`, đặt đơn `Ví Doanh Nghiệp` & hủy đơn Saga `C3→C2→C1` ở `/orders`, AI Copilot & Flash Sale `/flash-sales`, `/tenders`, `/post-sale`, `/profile`, và luồng duyệt PR nội bộ (`muahang@saoviet.vn` → `duyet@saoviet.vn`). |
| `test_e2e_03_seller_portal` | **Khu vực 3: Portal Chủ Shop (Seller)** | `/seller/dashboard` + nút xuất CSV; thêm SKU mới ở `/seller/products`; `/seller/inventory`, `/seller/tenders`, `/seller/profile`; `/seller/orders` & `/seller/settlements` (đối soát `17.424.000 ₫`, khóa đúng shop đăng nhập). |
| `test_e2e_04_admin_portal` | **Khu vực 4: Portal Admin** | `/admin/dashboard`; tạm ngưng/mở lại Shop ở `/admin/shops`; kiểm duyệt SKU ở `/admin/product-approvals`; `/admin/orders`, `/admin/operations` (KYB/Disputes/Settlements), `/admin/cloud-ops` (Chaos & Athena). |
| `test_e2e_05_cross_portal_multi_tab_workflow` | **Liên thông 4 Khu vực & Đa Tab** | Mở 3 tab song song (Buyer + Seller + Admin) xác nhận cô lập `sessionStorage`; Guest đăng ký Shop → Admin duyệt → Seller tạo SKU → Admin duyệt → hiện trên `/catalog` → Buyer đặt đơn VietQR → Seller giao hàng xuất Hóa đơn `HD-ANPHAT-...` → Buyer xem Hóa đơn VAT. |

## Cách chạy

```powershell
.\.venv\Scripts\python.exe -m pytest tests/e2e/ -v
```

*(Fixture `conftest.py` tự động kiểm tra/khởi chạy server `:8000` và `:3000`, reset dữ liệu demo trước mỗi test case, và kiểm tra 0 lỗi HTTP `5xx` + 0 JS uncaught exception).*
