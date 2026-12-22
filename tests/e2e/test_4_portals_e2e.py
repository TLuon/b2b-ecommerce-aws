"""Week 4 End-to-End Browser Test Suite for 4 Independent Portals:
1. Trang Khách (Guest Public)
2. Portal Khách hàng (Buyer)
3. Portal Chủ Shop (Seller)
4. Portal Admin (Platform Admin)
5. Cross-Portal Multi-Tab Integration
"""

from __future__ import annotations

import time

from tests.e2e.conftest import FRONTEND_URL, login_via_ui


def test_e2e_01_guest_public_portal(clean_context) -> None:
    """Khu vực 1 — Trang Khách: Home, Catalog filters/pagination, Shop storefront, SKU detail & LoginModal."""
    context, _http_500s, _page_errors = clean_context
    page = context.new_page()

    # 1. Homepage: 3 shops, 8 products, WebP images loaded, single footer
    page.goto(f"{FRONTEND_URL}/", wait_until="networkidle")
    assert page.locator("footer").count() == 1
    body = page.inner_text("body")
    assert "An Phát" in body and "Minh Long" in body and "Hoàng Gia" in body
    broken_imgs = page.evaluate(
        "() => Array.from(document.images).filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src)"
    )
    assert broken_imgs == [], f"Broken images on /: {broken_imgs}"

    # 2. Catalog: category filter, sort, pagination, header search
    page.goto(f"{FRONTEND_URL}/catalog", wait_until="networkidle")
    page.locator("select").first.select_option("STATIONERY")
    page.wait_for_timeout(600)
    assert "category=STATIONERY" in page.url
    page.locator('header input[type="text"]').fill("A4")
    page.get_by_role("button", name="Tìm kiếm").click()
    page.wait_for_timeout(700)
    assert "search=A4" in page.url and "A4" in page.inner_text("body")

    # 3. Shop storefront + Guest Chat -> LoginModal
    page.goto(f"{FRONTEND_URL}/shops/SHOP-ANPHAT", wait_until="networkidle")
    assert "An Phát" in page.inner_text("body")
    page.get_by_role("button", name="Chat với Shop").click()
    page.wait_for_timeout(300)
    assert "Đăng nhập để tiếp tục mua sắm" in page.inner_text("body")
    page.locator("div.fixed button").first.click()
    page.wait_for_timeout(200)

    # 4. Product detail + Guest Order -> LoginModal
    page.goto(f"{FRONTEND_URL}/products/A4-DD70", wait_until="networkidle")
    page.get_by_role("button", name="+", exact=True).click()
    page.get_by_role("button", name="Đặt Mua / Tạo Đơn B2B").click()
    page.wait_for_timeout(300)
    assert "Đăng nhập để tiếp tục mua sắm" in page.inner_text("body")

    # 5. Registration forms render cleanly
    page.goto(f"{FRONTEND_URL}/register", wait_until="networkidle")
    assert page.get_by_role("button", name="Đăng ký & Vào Sàn Ngay").is_visible()
    page.goto(f"{FRONTEND_URL}/register-shop", wait_until="networkidle")
    assert page.get_by_role("button", name="Gửi Hồ Sơ Đăng Ký Gian Hàng").is_visible()


def test_e2e_02_buyer_portal(clean_context) -> None:
    """Khu vực 2 — Portal Khách hàng: Cart, VietQR & Wallet Checkout, Cancel Saga, Wallet Top-up, PR & Sub-pages."""
    context, _http_500s, _page_errors = clean_context
    page = context.new_page()

    # 1. Guest -> LoginModal -> Auto-add to /cart -> /checkout -> /cart persistence
    page.goto(f"{FRONTEND_URL}/products/A4-DD70", wait_until="networkidle")
    page.get_by_role("button", name="+", exact=True).click()
    page.get_by_role("button", name="Đặt Mua / Tạo Đơn B2B").click()
    page.wait_for_timeout(300)
    modal = page.locator("div.fixed").last
    modal.locator('input[type="email"]').fill("duyet@saoviet.vn")
    modal.locator('input[type="password"]').fill("123456")
    modal.get_by_role("button", name="Đăng nhập").click()
    page.wait_for_timeout(1400)
    assert "/cart" in page.url and "A4-DD70" in page.inner_text("body")

    page.get_by_role("button", name="Tiến hành Thanh toán / Gửi PR").click()
    page.wait_for_timeout(700)
    assert "/checkout" in page.url
    page.get_by_role("button", name="Giỏ hàng").click()
    page.wait_for_timeout(700)
    assert "/cart" in page.url and "A4-DD70" in page.inner_text("body")

    # 2. VietQR checkout & confirm
    page.get_by_role("button", name="Tiến hành Thanh toán / Gửi PR").click()
    page.wait_for_timeout(700)
    page.get_by_role("button", name="Xác nhận Đặt hàng").click()
    page.wait_for_timeout(1400)
    assert "9344566957" in page.inner_text("body")
    page.get_by_role("button", name="Tôi đã chuyển khoản (Xác nhận thanh toán)").click()
    page.wait_for_timeout(1200)
    assert "CONFIRMED" in page.inner_text("body")

    # 3. Wallet tier & VietQR top-up
    page.goto(f"{FRONTEND_URL}/wallet", wait_until="networkidle")
    page.wait_for_timeout(600)
    assert "Giảm 1.5% ưu đãi" in page.inner_text("body")
    page.get_by_role("button", name="Nạp tiền vào Ví").click()
    page.wait_for_timeout(300)
    page.get_by_role("button", name="Tạo mã QR Vietcombank").click()
    page.wait_for_timeout(700)
    assert "9344566957" in page.inner_text("body")
    page.get_by_role("button", name="Tôi đã chuyển khoản (Xác nhận)").click()
    page.wait_for_timeout(900)
    assert "Nạp thành công" in page.inner_text("body")

    # 4. Wallet Checkout -> Cancel Order Saga on /orders
    page.goto(f"{FRONTEND_URL}/products/CLIP-32", wait_until="networkidle")
    page.get_by_role("button", name="Đặt Mua / Tạo Đơn B2B").click()
    page.wait_for_timeout(700)
    page.get_by_role("button", name="Tiến hành Thanh toán / Gửi PR").click()
    page.wait_for_timeout(700)
    page.get_by_role("button", name="Ví Doanh Nghiệp").click()
    page.get_by_role("button", name="Xác nhận Đặt hàng").click()
    page.wait_for_timeout(1200)
    assert "CONFIRMED" in page.inner_text("body")

    page.goto(f"{FRONTEND_URL}/orders", wait_until="networkidle")
    page.wait_for_timeout(700)
    page.get_by_role("button", name="Hủy đơn").first.click()
    page.wait_for_timeout(300)
    page.locator("textarea").last.fill("E2E Test Cancel Saga")
    page.get_by_role("button", name="Xác nhận Hủy đơn").click()
    page.wait_for_timeout(1200)
    orders_text = page.inner_text("body")
    assert "CANCELLED_BY_BUYER" in orders_text or "Khách đã hủy" in orders_text

    # 5. Flash Sale & AI Copilot, Tenders, Post-Sale, Profile
    page.goto(f"{FRONTEND_URL}/flash-sales", wait_until="networkidle")
    page.get_by_role("button", name="Tìm Kiếm AI").click()
    page.wait_for_timeout(600)
    page.get_by_role("button", name="Lên Combo Tối Ưu").click()
    page.wait_for_timeout(800)
    page.get_by_role("button", name="Săn Ngay 1 Suất Flash Sale").first.click()
    page.wait_for_timeout(800)

    page.goto(f"{FRONTEND_URL}/tenders", wait_until="networkidle")
    assert "TND-2026-001" in page.inner_text("body")
    page.goto(f"{FRONTEND_URL}/post-sale", wait_until="networkidle")
    assert "TCK-2026-0001" in page.inner_text("body")
    page.goto(f"{FRONTEND_URL}/profile", wait_until="networkidle")
    assert "Trụ sở chính" in page.inner_text("body") or "Địa chỉ" in page.inner_text("body")

    # 6. Internal PR Workflow (Requester > 5M -> Approver approves)
    req_ctx = context.browser.new_context(viewport={"width": 1366, "height": 860})
    req_page = req_ctx.new_page()
    login_via_ui(req_page, "muahang@saoviet.vn")
    req_page.goto(f"{FRONTEND_URL}/cart", wait_until="networkidle")
    req_page.get_by_role("button", name="+ Chọn nhanh giỏ Demo 3 Shop (60 A4 + 2 Mực + 3 Ghế)").click()
    req_page.wait_for_timeout(1000)
    assert "31.486.400" in req_page.inner_text("body")
    req_page.get_by_role("button", name="Tiến hành Thanh toán / Gửi PR").click()
    req_page.wait_for_timeout(700)
    req_page.get_by_role("button", name="Xác nhận Đặt hàng").click()
    req_page.wait_for_timeout(1000)
    req_page.get_by_role("button", name="Gửi Yêu Cầu Phê Duyệt Nội Bộ (PR)").click()
    req_page.wait_for_timeout(1000)
    assert "PR-" in req_page.inner_text("body")
    req_ctx.close()

    page.goto(f"{FRONTEND_URL}/purchase-requests", wait_until="networkidle")
    page.wait_for_timeout(800)
    page.get_by_role("button", name="Phê duyệt & Tạo Đơn Hàng").first.click()
    page.wait_for_timeout(1400)
    assert "Đã duyệt" in page.inner_text("body")


def test_e2e_03_seller_portal(clean_context) -> None:
    """Khu vực 3 — Portal Chủ Shop: Dashboard, Add SKU, Inventory, Orders/Settlements, Vouchers/Tenders, Profile."""
    context, _http_500s, _page_errors = clean_context
    page = context.new_page()
    login_via_ui(page, "anphat@officehub.vn")
    assert "/seller" in page.url

    # 1. Dashboard
    page.goto(f"{FRONTEND_URL}/seller/dashboard", wait_until="networkidle")
    assert "SHOP-ANPHAT" in page.inner_text("body")
    assert page.get_by_role("button", name="Xuất CSV Đối soát").is_visible()

    # 2. Add new SKU
    page.goto(f"{FRONTEND_URL}/seller/products", wait_until="networkidle")
    page.get_by_role("button", name="Thêm Sản phẩm Mới").click()
    page.wait_for_timeout(300)
    sku = f"E2E-SKU-{int(time.time()) % 10000}"
    form = page.locator("form").last
    form.locator("input").first.fill(sku)
    form.locator("input").nth(1).fill("Giấy Note E2E Test")
    form.get_by_role("button", name="Lưu & Gửi Duyệt").click()
    page.wait_for_timeout(1000)
    assert sku in page.inner_text("body")

    # 3. Inventory, Vouchers, Tenders, Profile
    page.goto(f"{FRONTEND_URL}/seller/inventory", wait_until="networkidle")
    assert "A4-DD70" in page.inner_text("body")
    page.goto(f"{FRONTEND_URL}/seller/tenders", wait_until="networkidle")
    assert "TND-2026-001" in page.inner_text("body")
    page.goto(f"{FRONTEND_URL}/seller/profile", wait_until="networkidle")
    assert "An Phát" in page.inner_text("body")

    # 4. Orders & Settlements (stays on route, shows 17.424.000, hides 3-shop switcher)
    page.goto(f"{FRONTEND_URL}/seller/orders", wait_until="networkidle")
    page.wait_for_timeout(700)
    assert "/seller/orders" in page.url
    seller_text = page.inner_text("body")
    assert "17.424.000" in seller_text
    assert "Minh Long (In ấn)" not in seller_text

    page.goto(f"{FRONTEND_URL}/seller/settlements", wait_until="networkidle")
    page.wait_for_timeout(600)
    assert "/seller/settlements" in page.url


def test_e2e_04_admin_portal(clean_context) -> None:
    """Khu vực 4 — Portal Admin: Dashboard, Shop Approvals/Suspend, Product Approvals, Orders, Operations, CloudOps."""
    context, _http_500s, _page_errors = clean_context
    page = context.new_page()
    login_via_ui(page, "admin@officehub.vn")
    assert "/admin" in page.url

    page.goto(f"{FRONTEND_URL}/admin/dashboard", wait_until="networkidle")
    assert "31.486.400" in page.inner_text("body")

    page.goto(f"{FRONTEND_URL}/admin/shops", wait_until="networkidle")
    page.wait_for_timeout(600)
    page.get_by_role("button", name="Tạm ngưng").first.click()
    page.wait_for_timeout(600)
    page.get_by_role("button", name="Mở lại").first.click()
    page.wait_for_timeout(600)

    page.goto(f"{FRONTEND_URL}/admin/product-approvals", wait_until="networkidle")
    page.get_by_role("button", name="APPROVED").click()
    page.wait_for_timeout(400)
    assert "A4-DD70" in page.inner_text("body")

    page.goto(f"{FRONTEND_URL}/admin/orders", wait_until="networkidle")
    assert "O-20261129-0001" in page.inner_text("body")
    page.goto(f"{FRONTEND_URL}/admin/operations", wait_until="networkidle")
    assert "COMP-003" in page.inner_text("body")
    page.goto(f"{FRONTEND_URL}/admin/cloud-ops", wait_until="networkidle")
    assert "Chaos Engineering" in page.inner_text("body") or "Athena" in page.inner_text("body")


def test_e2e_05_cross_portal_multi_tab_workflow(clean_context) -> None:
    """Liên thông chéo 4 khu vực trên 3 tab song song (Guest -> Shop/SKU Approval -> VietQR Order -> Deliver -> Invoice)."""
    context, _http_500s, _page_errors = clean_context
    tab_buyer = context.new_page()
    tab_seller = context.new_page()
    tab_admin = context.new_page()

    # 1. Multi-tab session isolation
    login_via_ui(tab_buyer, "duyet@saoviet.vn")
    login_via_ui(tab_seller, "anphat@officehub.vn")
    login_via_ui(tab_admin, "admin@officehub.vn")

    tab_buyer.reload(wait_until="networkidle")
    tab_seller.reload(wait_until="networkidle")
    tab_admin.reload(wait_until="networkidle")
    assert "Trần Thị Duyệt" in tab_buyer.inner_text("body")
    assert "/seller" in tab_seller.url
    assert "/admin" in tab_admin.url

    # 2. Guest registers a new Shop (KV1) -> Admin approves (KV4)
    reg_ctx = context.browser.new_context(viewport={"width": 1366, "height": 860})
    rpage = reg_ctx.new_page()
    ts = int(time.time())
    rpage.goto(f"{FRONTEND_URL}/register-shop", wait_until="networkidle")
    rpage.locator('input[placeholder*="Thành Công"]').fill(f"Shop E2E {ts}")
    rpage.locator('input[placeholder*="0312345678"]').fill(f"038{ts % 10000000:07d}")
    rpage.locator('input[placeholder*="Nguyễn Văn A"]').fill("Chủ Shop E2E")
    rpage.locator('input[type="email"]').fill(f"shope2e{ts}@officehub.vn")
    rpage.locator('input[type="password"]').fill("123456")
    rpage.get_by_role("button", name="Gửi Hồ Sơ Đăng Ký Gian Hàng").click()
    rpage.wait_for_timeout(1000)
    assert "PENDING_APPROVAL" in rpage.inner_text("body")
    reg_ctx.close()

    tab_admin.goto(f"{FRONTEND_URL}/admin/shops", wait_until="networkidle")
    tab_admin.wait_for_timeout(600)
    tab_admin.get_by_role("button", name="Duyệt").first.click()
    tab_admin.wait_for_timeout(800)

    # 3. Seller adds SKU (KV3) -> Admin approves (KV4) -> Buyer sees in /catalog (KV1/2)
    tab_seller.goto(f"{FRONTEND_URL}/seller/products", wait_until="networkidle")
    tab_seller.get_by_role("button", name="Thêm Sản phẩm Mới").click()
    tab_seller.wait_for_timeout(300)
    sku_code = f"CROSS-{ts % 10000}"
    sku_name = f"Bút Liên Thông {ts % 1000}"
    form = tab_seller.locator("form").last
    form.locator("input").first.fill(sku_code)
    form.locator("input").nth(1).fill(sku_name)
    form.get_by_role("button", name="Lưu & Gửi Duyệt").click()
    tab_seller.wait_for_timeout(1000)

    tab_admin.goto(f"{FRONTEND_URL}/admin/product-approvals", wait_until="networkidle")
    tab_admin.get_by_role("button", name="PENDING_REVIEW").click()
    tab_admin.wait_for_timeout(600)
    tab_admin.get_by_role("button", name="Duyệt").first.click()
    tab_admin.wait_for_timeout(800)

    tab_buyer.goto(f"{FRONTEND_URL}/catalog?search={sku_code}", wait_until="networkidle")
    tab_buyer.wait_for_timeout(700)
    assert sku_name in tab_buyer.inner_text("body")

    # 4. Buyer places VietQR order (KV2) -> Seller delivers & issues VAT invoice (KV3) -> Buyer views invoice (KV2)
    tab_buyer.goto(f"{FRONTEND_URL}/products/A4-DD70", wait_until="networkidle")
    tab_buyer.get_by_role("button", name="Đặt Mua / Tạo Đơn B2B").click()
    tab_buyer.wait_for_timeout(700)
    tab_buyer.get_by_role("button", name="Tiến hành Thanh toán / Gửi PR").click()
    tab_buyer.wait_for_timeout(700)
    tab_buyer.get_by_role("button", name="Xác nhận Đặt hàng").click()
    tab_buyer.wait_for_timeout(1200)
    tab_buyer.get_by_role("button", name="Tôi đã chuyển khoản (Xác nhận thanh toán)").click()
    tab_buyer.wait_for_timeout(1200)

    tab_seller.goto(f"{FRONTEND_URL}/seller/orders", wait_until="networkidle")
    tab_seller.wait_for_timeout(800)
    tab_seller.get_by_role("button", name="Bàn giao vận chuyển (IN_TRANSIT)").first.click()
    tab_seller.wait_for_timeout(700)
    tab_seller.get_by_role("button", name="Giao thành công → Xuất Hóa đơn GTGT & Đối soát").first.click()
    tab_seller.wait_for_timeout(900)
    assert "HD-ANPHAT-" in tab_seller.inner_text("body")

    tab_buyer.goto(f"{FRONTEND_URL}/orders", wait_until="networkidle")
    tab_buyer.wait_for_timeout(700)
    tab_buyer.get_by_role("button", name="Hóa đơn VAT").first.click()
    tab_buyer.wait_for_timeout(700)
    assert "HD-ANPHAT-" in tab_buyer.inner_text("body")
