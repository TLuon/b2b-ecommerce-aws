"""
Generate high-resolution local WebP media assets for OfficeHub B2B (Task A1).
Creates:
  - Shop logos (400x400, 1:1) & banners (1280x400, 16:5) under backend/static/uploads/shops/
  - Product main images + 3 gallery images (800x800, 1:1) under backend/static/uploads/products/
  - Homepage Hero & Flash Sale campaign banners (1280x400, 16:5) under backend/static/uploads/campaigns/

Run:
  python scripts/prepare_media_assets.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
UPLOADS_DIR = ROOT_DIR / "backend" / "static" / "uploads"


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def _draw_gradient(size: Tuple[int, int], c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> Image.Image:
    w, h = size
    img = Image.new("RGB", (w, h), c1)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return img


def _make_shop_logo(shop_id: str, title: str, subtitle: str, bg1: Tuple[int, int, int], bg2: Tuple[int, int, int], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    img = _draw_gradient((400, 400), bg1, bg2)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([24, 24, 376, 376], radius=48, outline=(255, 255, 255), width=4)
    f_big = _load_font(62, bold=True)
    f_sub = _load_font(24, bold=False)
    abbr = title[:2].upper()
    draw.text((200, 155), abbr, fill=(255, 255, 255), font=f_big, anchor="mm")
    draw.text((200, 245), title, fill=(255, 255, 255), font=_load_font(28, bold=True), anchor="mm")
    draw.text((200, 290), subtitle, fill=(226, 232, 240), font=f_sub, anchor="mm")
    img.save(out, format="WEBP", quality=90)


def _make_banner(title: str, subtitle: str, badge: str, bg1: Tuple[int, int, int], bg2: Tuple[int, int, int], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    img = _draw_gradient((1280, 400), bg1, bg2)
    draw = ImageDraw.Draw(img)
    # Decorative circles
    draw.ellipse([960, -80, 1340, 300], fill=(255, 255, 255, 25) if img.mode == "RGBA" else bg2, outline=(255, 255, 255), width=2)
    draw.rounded_rectangle([72, 64, 330, 108], radius=22, fill=(234, 88, 12))
    draw.text((201, 86), badge, fill=(255, 255, 255), font=_load_font(19, bold=True), anchor="mm")
    draw.text((72, 145), title, fill=(255, 255, 255), font=_load_font(48, bold=True))
    draw.text((72, 220), subtitle, fill=(241, 245, 249), font=_load_font(26, bold=False))
    draw.rounded_rectangle([72, 285, 310, 335], radius=10, fill=(255, 255, 255))
    draw.text((191, 310), "OFFICEHUB B2B MALL", fill=bg1, font=_load_font(18, bold=True), anchor="mm")
    img.save(out, format="WEBP", quality=90)


def _make_product_image(
    sku: str,
    name: str,
    shop_label: str,
    category_label: str,
    accent: Tuple[int, int, int],
    variant_label: str,
    out: Path,
) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    img = _draw_gradient((800, 800), (248, 250, 252), (226, 232, 240))
    draw = ImageDraw.Draw(img)

    # Top bar
    draw.rectangle([0, 0, 800, 84], fill=accent)
    draw.text((36, 42), shop_label, fill=(255, 255, 255), font=_load_font(24, bold=True), anchor="lm")
    draw.text((764, 42), sku, fill=(255, 255, 255), font=_load_font(22, bold=True), anchor="rm")

    # Center product card illustration box
    draw.rounded_rectangle([90, 140, 710, 560], radius=32, fill=(255, 255, 255), outline=accent, width=4)
    draw.rounded_rectangle([240, 200, 560, 440], radius=24, fill=accent)
    draw.text((400, 300), sku, fill=(255, 255, 255), font=_load_font(36, bold=True), anchor="mm")
    draw.text((400, 360), variant_label, fill=(241, 245, 249), font=_load_font(24, bold=False), anchor="mm")
    draw.text((400, 495), category_label, fill=(71, 85, 105), font=_load_font(24, bold=True), anchor="mm")

    # Product title footer
    lines = [name[i : i + 36] for i in range(0, min(len(name), 72), 36)]
    y = 625
    for line in lines:
        draw.text((400, y), line, fill=(15, 23, 42), font=_load_font(28, bold=True), anchor="mm")
        y += 40

    draw.text((400, 745), "Chính hãng B2B · Xuất hóa đơn GTGT · Giá sỉ 4 bậc", fill=(100, 116, 139), font=_load_font(20, bold=False), anchor="mm")
    img.save(out, format="WEBP", quality=90)


def main() -> None:
    shops = [
        ("SHOP-ANPHAT", "An Phát", "Văn phòng phẩm", (37, 99, 235), (30, 64, 175), "An Phát Paper & Stationery", "Giấy in Double A · Bút viết · Bìa hồ sơ B2B"),
        ("SHOP-MINHLONG", "Minh Long", "In ấn & Máy móc", (124, 58, 237), (91, 33, 182), "Minh Long Printing Supplies", "Máy in LaserJet · Hộp mực HP & Canon chính hãng"),
        ("SHOP-HOANGGIA", "Hoàng Gia", "Nội thất & Bảo hộ", (13, 148, 136), (17, 94, 89), "Hoàng Gia Office & Safety", "Ghế công thái học · Thiết bị bảo hộ lao động"),
        ("SHOP-TEST-SUSPENDED", "Test Shop", "Kiểm thử", (100, 116, 139), (71, 85, 105), "Shop Tạm Ngưng", "Kiểm thử FR-11"),
    ]
    for sid, short, cat, c1, c2, full_name, desc in shops:
        _make_shop_logo(sid, short, cat, c1, c2, UPLOADS_DIR / "shops" / sid / "logo.webp")
        _make_banner(full_name, desc, f"GIAN HÀNG {short.upper()}", c1, c2, UPLOADS_DIR / "shops" / sid / "banner.webp")

    # Campaign & Hero banners
    _make_banner(
        "Siêu Hội Mua Sắm Doanh Nghiệp B2B",
        "Gom đơn 3 Shop chính hãng · Chiết khấu sỉ 4 bậc · Thanh toán VietQR & Net-30",
        "OFFICEHUB B2B MALL",
        (234, 88, 12),
        (194, 65, 12),
        UPLOADS_DIR / "campaigns" / "hero-main.webp",
    )
    _make_banner(
        "Flash Sale Giờ Vàng — Giảm tới 20%",
        "Mực in Canon 325 & Giấy A4 Double A 70gsm · Số lượng có hạn",
        "FLASH SALE",
        (220, 38, 38),
        (153, 27, 27),
        UPLOADS_DIR / "campaigns" / "flash-sale-banner.webp",
    )
    _make_banner(
        "Setup Văn Phòng Mới — Tiết Kiệm 15%",
        "Combo Bàn ghế Ergonomic + Máy in + Văn phòng phẩm giao tận nơi",
        "COMBO DOANH NGHIỆP",
        (37, 99, 235),
        (30, 58, 138),
        UPLOADS_DIR / "campaigns" / "promo-combo.webp",
    )

    products = [
        ("SHOP-ANPHAT", "A4-DD70", "Giấy A4 Double A 70gsm (5 ram/thùng)", "Văn phòng phẩm", (37, 99, 235)),
        ("SHOP-ANPHAT", "PEN-TL027", "Bút bi Thiên Long TL-027 (20 cây/hộp)", "Văn phòng phẩm", (37, 99, 235)),
        ("SHOP-ANPHAT", "FILE-BIA7", "Bìa còng 7cm chuyên dụng", "Văn phòng phẩm", (37, 99, 235)),
        ("SHOP-ANPHAT", "CLIP-32", "Kẹp bướm 32mm (12 cái/hộp)", "Văn phòng phẩm", (37, 99, 235)),
        ("SHOP-MINHLONG", "TONER-HP78A", "Hộp mực in HP 78A chính hãng", "In ấn & Máy móc", (124, 58, 237)),
        ("SHOP-MINHLONG", "INK-CAN325", "Hộp mực in Canon 325 chính hãng", "In ấn & Máy móc", (124, 58, 237)),
        ("SHOP-MINHLONG", "PRN-HP404DN", "Máy in HP LaserJet Pro M404dn", "In ấn & Máy móc", (124, 58, 237)),
        ("SHOP-HOANGGIA", "CHAIR-ERGO", "Ghế công thái học Ergonomic X1", "Nội thất & Bảo hộ", (13, 148, 136)),
        ("SHOP-HOANGGIA", "HELMET-SAFE", "Mũ bảo hộ lao động tiêu chuẩn", "Nội thất & Bảo hộ", (13, 148, 136)),
        ("SHOP-HOANGGIA", "GLOVE-PU", "Găng tay phủ PU (12 đôi/hộp)", "Nội thất & Bảo hộ", (13, 148, 136)),
        ("SHOP-TEST-SUSPENDED", "SUSP-ITEM", "Sản phẩm thuộc Shop Tạm Ngưng", "Kiểm thử", (100, 116, 139)),
    ]
    variants = [
        ("cover.webp", "Ảnh Bìa Chính"),
        ("gallery-1.webp", "Góc Chụp Thực Tế"),
        ("gallery-2.webp", "Quy Cách Đóng Thùng"),
        ("gallery-3.webp", "Tem Chính Hãng & VAT"),
    ]
    for sid, sku, name, cat, color in products:
        for fname, vlabel in variants:
            _make_product_image(
                sku=sku,
                name=name,
                shop_label=sid,
                category_label=cat,
                accent=color,
                variant_label=vlabel,
                out=UPLOADS_DIR / "products" / sku / fname,
            )

    total = len(list(UPLOADS_DIR.rglob("*.webp")))
    print(f"Prepared {total} WebP media assets under {UPLOADS_DIR}")


if __name__ == "__main__":
    main()
