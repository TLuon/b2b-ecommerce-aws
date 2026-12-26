"""
Generate 15-slide presentation for OfficeHub B2B Enterprise (AWS Saga Pattern).
Outputs:
  - docs/slides/OfficeHub-Saga.pptx
Uses sanitized copies of evidence images (masking AWS Account IDs, ARNs & bank account numbers)
stored in a temporary scratch directory without modifying original evidence files.
"""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

ROOT_DIR = Path(__file__).resolve().parents[2]
OUT_PPTX = ROOT_DIR / "docs" / "slides" / "OfficeHub-Saga.pptx"
SCRATCH_ASSETS = Path(
    r"C:\Users\ADMIN\.gemini\antigravity\brain\d9f4caa0-59c1-4ca0-95b8-1308490ef6bd\scratch\slides_assets"
)

# Color Palette: Light background + Navy + AWS Orange + Forward Green + Compensation Red-Orange
BG_LIGHT = RGBColor(248, 250, 252)      # #F8FAFC
WHITE = RGBColor(255, 255, 255)
NAVY = RGBColor(15, 23, 42)             # #0F172A
NAVY_MID = RGBColor(30, 58, 138)        # #1E3A8A
AWS_ORANGE = RGBColor(255, 153, 0)      # #FF9900
ACCENT_ORANGE = RGBColor(234, 88, 12)   # #EA580C
SLATE_TEXT = RGBColor(51, 65, 85)       # #334155
SLATE_MUTED = RGBColor(100, 116, 139)   # #64748B
BORDER_GRAY = RGBColor(203, 213, 225)   # #CBD5E1

FWD_GREEN = RGBColor(5, 150, 105)       # #059669
FWD_BG = RGBColor(236, 253, 245)        # #ECFDF5
COMP_RED = RGBColor(220, 38, 38)        # #DC2626
COMP_BG = RGBColor(254, 242, 242)       # #FEF2F2
BLUE_LIGHT = RGBColor(239, 246, 255)    # #EFF6FF

FONT_NAME = "Times New Roman"
TOTAL_SLIDES = 15


def _solid_mask(img: Image.Image, box_frac: tuple[float, float, float, float], fill_rgb: tuple[int, int, int]) -> None:
    """Cover an exact fractional bounding box with a solid rectangle matching surrounding background."""
    w, h = img.size
    box = (int(w * box_frac[0]), int(h * box_frac[1]), int(w * box_frac[2]), int(h * box_frac[3]))
    draw = ImageDraw.Draw(img)
    draw.rectangle(box, fill=fill_rgb)


def prepare_sanitized_images() -> dict[str, Path]:
    SCRATCH_ASSETS.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    # 1. Step Functions Console graphs (keep full Graph View without cutting left edge; no Account ID in cropped region)
    sfn_configs = [
        ("sfn_graph", ROOT_DIR / "evidence/week-2/06-aws-step-functions-graph.png", (0.195, 0.33, 0.535, 0.90)),
        ("sfn_t2", ROOT_DIR / "evidence/week-2/17-aws-sfn-fail-t2-out-of-stock.png", (0.275, 0.33, 0.535, 0.88)),
        ("sfn_t3", ROOT_DIR / "evidence/week-2/18-aws-sfn-fail-t3-payment.png", (0.240, 0.33, 0.535, 0.88)),
        ("sfn_t4", ROOT_DIR / "evidence/week-2/19-aws-sfn-fail-t4-shipping.png", (0.240, 0.33, 0.535, 0.88)),
        ("sfn_dlq", ROOT_DIR / "evidence/week-2/20-aws-sfn-fail-dlq.png", (0.240, 0.33, 0.535, 0.88)),
    ]
    for key, src, crop_box in sfn_configs:
        if src.exists():
            dst = SCRATCH_ASSETS / f"{key}.png"
            with Image.open(src) as im:
                rgb = im.convert("RGB")
                w, h = rgb.size
                cropped = rgb.crop((int(w * crop_box[0]), int(h * crop_box[1]), int(w * crop_box[2]), int(h * crop_box[3])))
                cropped.save(dst, format="PNG")
            paths[key] = dst

    # 2. CloudFormation Stack: keep OfficeHub-B2B-Dev & CREATE_COMPLETE crystal clear; mask every 191950884909
    cfn_src = ROOT_DIR / "evidence/week-4/01-aws-cloudformation-stack.png"
    if cfn_src.exists():
        dst = SCRATCH_ASSETS / "cfn_stack.png"
        with Image.open(cfn_src) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            # Mask Account ID suffix on the second lab-default stack cleanly
            _solid_mask(rgb, (0.31, 0.56, 0.43, 0.61), (255, 255, 255))
            # Mask entire Outputs Value column where AlertTopicArn, AthenaResultsBucketName, DataLakeBucketName contain Account ID
            _solid_mask(rgb, (0.615, 0.555, 0.775, 0.87), (255, 255, 255))
            # Crop cleanly around Stacks(2) + OfficeHub-B2B-Dev Outputs (excludes AWS topbar Account ID)
            cropped = rgb.crop((int(w * 0.18), int(h * 0.14), int(w * 0.96), int(h * 0.91)))
            cropped.save(dst, format="PNG")
        paths["cfn_stack"] = dst

    # 3. EventBridge Bus: crop Event buses (1) table and solidly mask the ARN column containing Account ID
    evb_src = ROOT_DIR / "evidence/week-4/04-aws-eventbridge-bus.png"
    if evb_src.exists():
        dst = SCRATCH_ASSETS / "evb_bus.png"
        with Image.open(evb_src) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            _solid_mask(rgb, (0.64, 0.80, 0.855, 0.90), (255, 255, 255))
            cropped = rgb.crop((int(w * 0.18), int(h * 0.56), int(w * 0.97), int(h * 0.91)))
            cropped.save(dst, format="PNG")
        paths["evb_bus"] = dst

    # 4. Portal frames:
    # - Guest left empty intentionally because recorded Guest frame had Admin session in topbar
    # - Buyer: mask bank account number in topbar, subtitle under "Đơn hàng & Hóa đơn VAT B2B", and footer
    buyer_src = SCRATCH_ASSETS / "raw_buyer.png"
    if buyer_src.exists():
        dst = SCRATCH_ASSETS / "portal_buyer.png"
        with Image.open(buyer_src) as im:
            rgb = im.convert("RGB")
            _solid_mask(rgb, (0.31, 0.0, 0.46, 0.042), (15, 23, 42))        # topbar bank number
            _solid_mask(rgb, (0.245, 0.258, 0.375, 0.30), (248, 250, 252))   # subtitle bank number
            _solid_mask(rgb, (0.505, 0.855, 0.70, 0.96), (255, 255, 255))    # footer bank info
            rgb.save(dst, format="PNG")
        paths["buyer"] = dst

    for key in ("seller", "admin"):
        src = SCRATCH_ASSETS / f"raw_{key}.png"
        if src.exists():
            dst = SCRATCH_ASSETS / f"portal_{key}.png"
            with Image.open(src) as im:
                im.convert("RGB").save(dst, format="PNG")
            paths[key] = dst

    return paths


def set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def add_header(slide, title: str, tag: str, page_num: int) -> None:
    set_bg(slide, BG_LIGHT)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.12))
    bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()

    pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.6), Inches(0.30), Inches(2.7), Inches(0.34))
    pill.fill.solid(); pill.fill.fore_color.rgb = BLUE_LIGHT
    pill.line.color.rgb = NAVY_MID; pill.line.width = Pt(1)
    tf_p = pill.text_frame; tf_p.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf_p.paragraphs[0]; p.text = tag; p.alignment = PP_ALIGN.CENTER
    p.font.name = FONT_NAME; p.font.size = Pt(12); p.font.bold = True; p.font.color.rgb = NAVY_MID

    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.70), Inches(12.1), Inches(0.58))
    tf = tb.text_frame; tf.word_wrap = True
    p_t = tf.paragraphs[0]; p_t.text = title
    p_t.font.name = FONT_NAME; p_t.font.size = Pt(26); p_t.font.bold = True; p_t.font.color.rgb = NAVY

    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.36), Inches(1.4), Inches(0.06))
    line.fill.solid(); line.fill.fore_color.rgb = AWS_ORANGE; line.line.fill.background()

    ft = slide.shapes.add_textbox(Inches(0.6), Inches(7.05), Inches(12.1), Inches(0.32))
    pf = ft.text_frame.paragraphs[0]
    pf.text = f"OfficeHub B2B Enterprise · Nhóm Serverless · Slide {page_num}/{TOTAL_SLIDES}"
    pf.alignment = PP_ALIGN.RIGHT
    pf.font.name = FONT_NAME; pf.font.size = Pt(11); pf.font.color.rgb = SLATE_MUTED


def add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    body_lines: list[str],
    fill_color: RGBColor = WHITE,
    border_color: RGBColor = BORDER_GRAY,
    title_color: RGBColor = NAVY,
    body_size: int = 18,
):
    card = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    card.adjustments[0] = 0.04
    card.fill.solid(); card.fill.fore_color.rgb = fill_color
    card.line.color.rgb = border_color; card.line.width = Pt(1.5)

    tb = slide.shapes.add_textbox(Inches(left + 0.22), Inches(top + 0.16), Inches(width - 0.44), Inches(height - 0.30))
    tf = tb.text_frame; tf.word_wrap = True
    p0 = tf.paragraphs[0]; p0.text = title
    p0.font.name = FONT_NAME; p0.font.size = Pt(19); p0.font.bold = True; p0.font.color.rgb = title_color
    p0.space_after = Pt(6)

    for line in body_lines:
        p = tf.add_paragraph(); p.text = line
        p.font.name = FONT_NAME; p.font.size = Pt(body_size); p.font.color.rgb = SLATE_TEXT
        p.space_after = Pt(5)
    return card


def add_arrow_right(slide, left: float, top: float, width: float = 0.35, height: float = 0.28, color: RGBColor = NAVY_MID):
    arr = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(left), Inches(top), Inches(width), Inches(height))
    arr.fill.solid(); arr.fill.fore_color.rgb = color; arr.line.fill.background()


def add_image_with_caption(slide, img_path: Path | None, left: float, top: float, width: float, height: float, caption: str, missing_note: str = ""):
    frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    frame.fill.solid(); frame.fill.fore_color.rgb = WHITE
    frame.line.color.rgb = BORDER_GRAY; frame.line.width = Pt(1.2)

    if img_path and img_path.exists():
        with Image.open(img_path) as im:
            iw, ih = im.size
        box_ratio = width / height
        img_ratio = iw / ih
        if img_ratio > box_ratio:
            pw = width - 0.12
            ph = pw / img_ratio
        else:
            ph = height - 0.12
            pw = ph * img_ratio
        px = left + (width - pw) / 2
        py = top + (height - ph) / 2
        slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), width=Inches(pw), height=Inches(ph))
    else:
        tb = slide.shapes.add_textbox(Inches(left + 0.25), Inches(top + height / 2 - 0.55), Inches(width - 0.5), Inches(1.1))
        tf = tb.text_frame; tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = missing_note or "Khung trống — Cần bổ sung ảnh chụp màn hình"
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_NAME; p.font.size = Pt(16); p.font.bold = True; p.font.color.rgb = COMP_RED

    cap_tb = slide.shapes.add_textbox(Inches(left), Inches(top + height + 0.04), Inches(width), Inches(0.32))
    cap_tf = cap_tb.text_frame; cap_tf.word_wrap = True
    cp = cap_tf.paragraphs[0]; cp.text = caption; cp.alignment = PP_ALIGN.CENTER
    cp.font.name = FONT_NAME; cp.font.size = Pt(13); cp.font.italic = True; cp.font.color.rgb = SLATE_MUTED


def build_deck() -> None:
    imgs = prepare_sanitized_images()
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: Cover (PHÁT)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, BG_LIGHT)
    left_strip = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.45), Inches(7.5))
    left_strip.fill.solid(); left_strip.fill.fore_color.rgb = NAVY; left_strip.line.fill.background()
    orange_bar = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.45), Inches(0), Inches(0.14), Inches(7.5))
    orange_bar.fill.solid(); orange_bar.fill.fore_color.rgb = AWS_ORANGE; orange_bar.line.fill.background()

    badge = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.1), Inches(1.0), Inches(3.8), Inches(0.46))
    badge.fill.solid(); badge.fill.fore_color.rgb = NAVY; badge.line.fill.background()
    btf = badge.text_frame; btf.vertical_anchor = MSO_ANCHOR.MIDDLE
    bp = btf.paragraphs[0]; bp.text = "ĐỒ ÁN AWS CLOUD COMPUTING"; bp.alignment = PP_ALIGN.CENTER
    bp.font.name = FONT_NAME; bp.font.size = Pt(15); bp.font.bold = True; bp.font.color.rgb = AWS_ORANGE

    tb1 = s1.shapes.add_textbox(Inches(1.1), Inches(1.70), Inches(11.4), Inches(2.4))
    tf1 = tb1.text_frame; tf1.word_wrap = True
    p = tf1.paragraphs[0]
    p.text = "Shopping Cart & Payment Using the Saga Pattern with Step Functions (with Transaction Compensation)"
    p.font.name = FONT_NAME; p.font.size = Pt(32); p.font.bold = True; p.font.color.rgb = NAVY; p.space_after = Pt(12)
    p2 = tf1.add_paragraph()
    p2.text = "Hệ thống Thương mại Điện tử Đa Gian hàng OfficeHub B2B Enterprise"
    p2.font.name = FONT_NAME; p2.font.size = Pt(21); p2.font.bold = True; p2.font.color.rgb = ACCENT_ORANGE

    add_card(
        s1, 1.1, 4.40, 11.4, 2.40,
        "Nhóm Serverless — GVHD: Huỳnh Xuân Phụng",
        [
            "• Châu Minh Phát (24110294 — 40%): Saga Core, Catalog/Shop CRUD, Frontend Review, Deploy AWS",
            "• Trần Thanh Luôn (24110280 — 60%): Auth JWT, Ví/VietQR/Hủy Saga, Layout, E2E, IaC",
            "• Repository: https://github.com/TLuon/b2b-ecommerce-aws",
        ],
        fill_color=WHITE, border_color=NAVY_MID, title_color=NAVY_MID, body_size=18,
    )
    add_notes(
        s1,
        "PHÁT [25s]: Em xin chào thầy Huỳnh Xuân Phụng. Nhóm Serverless gồm em Châu Minh Phát (40%) và bạn Trần Thanh Luôn (60%) "
        "xin trình bày đồ án Giỏ hàng và Thanh toán B2B áp dụng Saga Pattern với AWS Step Functions trên hệ thống OfficeHub B2B Enterprise."
    )

    # =========================================================================
    # SLIDE 2: Problem Statement (PHÁT)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "Bài toán: Giao dịch B2B Đa Gian Hàng dễ lỗi giữa chừng", "1. BỐI CẢNH & VẤN ĐỀ", 2)
    add_card(
        s2, 0.6, 1.62, 12.1, 2.45,
        "Thách thức khi một đơn hàng B2B mua từ nhiều Shop cùng lúc",
        [
            "• Một đơn B2B có thể gom sản phẩm từ 3 gian hàng độc lập cùng lúc.",
            "• Giao dịch đi qua nhiều bước: kiểm tra → giữ tồn kho → trừ tiền → tạo vận đơn.",
            "• Lỗi ở bước sau khiến kho bị kẹt, tiền đã trừ nhưng đơn không thành công.",
        ],
        body_size=18,
    )
    add_card(s2, 0.6, 4.35, 3.7, 2.3, "1. Kho đã giữ hàng", ["available_qty giảm", "locked_qty treo nếu không trả"], fill_color=FWD_BG, border_color=FWD_GREEN, title_color=FWD_GREEN, body_size=18)
    add_arrow_right(s2, 4.45, 5.35, 0.4, 0.3, COMP_RED)
    add_card(s2, 5.0, 4.35, 3.7, 2.3, "2. Thanh toán / Vận đơn lỗi", ["Lỗi cổng VietQR / Ví", "Hoặc lỗi tạo vận đơn đối tác"], fill_color=COMP_BG, border_color=COMP_RED, title_color=COMP_RED, body_size=18)
    add_arrow_right(s2, 8.85, 5.35, 0.4, 0.3, COMP_RED)
    add_card(s2, 9.4, 4.35, 3.3, 2.3, "3. Hậu quả hệ thống", ["Lệch tồn kho & công nợ", "Mất toàn vẹn dữ liệu B2B"], fill_color=COMP_BG, border_color=ACCENT_ORANGE, title_color=ACCENT_ORANGE, body_size=18)
    add_notes(
        s2,
        "PHÁT [30s]: Trong thương mại điện tử B2B, doanh nghiệp thường đặt một đơn hàng gom nhiều nhà cung cấp. "
        "Khi giao dịch đi qua các bước độc lập như giữ kho, thanh toán và tạo vận đơn, nếu bước sau bị lỗi mà không có cơ chế hoàn tác tự động, "
        "hệ thống sẽ bị lệch tồn kho, kẹt công nợ hoặc trừ tiền nhưng đơn hàng bị treo."
    )

    # =========================================================================
    # SLIDE 3: B2B Domain Rules (LUÔN)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "Nghiệp vụ B2B Đặc thù trên Sàn OfficeHub", "2. NGHIỆP VỤ B2B", 3)
    add_card(s3, 0.6, 1.65, 5.9, 2.4, "Định danh & Phê duyệt Doanh nghiệp", [
        "• Kiểm tra KYB (VERIFIED) trước khi cho phép đặt hàng.",
        "• Duyệt PR nội bộ: Requester vượt hạn mức → Approver duyệt.",
    ], body_size=18)
    add_card(s3, 6.8, 1.65, 5.9, 2.4, "Chính sách Giá & Đặt hàng Sỉ", [
        "• Bắt buộc MOQ tối thiểu và bước nhảy số lượng.",
        "• Giá sỉ 4 bậc theo sản lượng và giá hợp đồng riêng.",
    ], body_size=18)
    add_card(s3, 0.6, 4.30, 5.9, 2.4, "Đa phương thức Thanh toán B2B", [
        "• Hỗ trợ VietQR, Ví doanh nghiệp và Công nợ Net-30.",
        "• Kiểm tra hạn mức tín dụng khả dụng khi chốt đơn.",
    ], body_size=18)
    add_card(s3, 6.8, 4.30, 5.9, 2.4, "Tách Vận đơn & Đối soát Sàn", [
        "• Tách vận đơn và xuất Hóa đơn GTGT riêng theo từng Shop.",
        "• Tự động tính phí hoa hồng sàn 5% cho mỗi đơn hoàn tất.",
    ], body_size=18)
    add_notes(
        s3,
        "LUÔN [45s]: Về nghiệp vụ B2B, hệ thống kiểm tra trạng thái KYB của doanh nghiệp, áp dụng quy trình phê duyệt PR nội bộ khi vượt hạn mức, "
        "bắt buộc số lượng tối thiểu MOQ và tính giá sỉ 4 bậc hoặc giá hợp đồng. Khi thanh toán, khách có thể chọn VietQR, Ví sàn hoặc Công nợ Net-30; "
        "sau đó đơn được tách vận đơn, xuất hóa đơn GTGT theo từng Shop và đối soát hoa hồng sàn 5%."
    )

    # =========================================================================
    # SLIDE 4: Why Saga + Step Functions (PHÁT)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "Vì sao chọn Saga Pattern + AWS Step Functions?", "3. LỰA CHỌN KIẾN TRÚC", 4)
    add_card(
        s4, 0.6, 1.65, 5.8, 4.95,
        "Transaction truyền thống / 2PC",
        [
            "• Khóa tài nguyên (DB lock) xuyên suốt toàn bộ giao dịch.",
            "• Giảm thông lượng, dễ nghẽn khi nhiều luồng tranh tồn kho.",
            "• Không phù hợp kiến trúc Serverless phân tách nhiều Lambda.",
            "• Thiếu cơ chế quan sát trực quan từng bước thành công/lỗi.",
        ],
        fill_color=COMP_BG, border_color=COMP_RED, title_color=COMP_RED, body_size=18,
    )
    add_card(
        s4, 6.9, 1.65, 5.8, 4.95,
        "Saga Orchestration + Step Functions",
        [
            "• Chia giao dịch thành các bước cục bộ + bước bù trừ.",
            "• Không giữ khóa lâu; dùng Optimistic Locking khi trừ kho.",
            "• Điều phối bằng ASL JSON, cấu hình Retry & Catch rõ ràng.",
            "• Theo dõi trực quan lịch sử từng bước ngay trên AWS Console.",
        ],
        fill_color=FWD_BG, border_color=FWD_GREEN, title_color=FWD_GREEN, body_size=18,
    )
    add_notes(
        s4,
        "PHÁT [35s]: Nếu dùng transaction truyền thống hay 2PC trong kiến trúc phân tán, các dịch vụ phải giữ khóa tài nguyên rất lâu gây nghẽn cổ chai. "
        "Vì vậy nhóm chọn Saga Orchestration bằng AWS Step Functions: mỗi bước chạy cục bộ, có Retry/Catch tự động bằng file ASL, "
        "và có giao diện đồ thị trực quan trên Console để kiểm tra lỗi."
    )

    # =========================================================================
    # SLIDE 5: Architecture (Separate Local FastAPI vs AWS Cloud) (LUÔN)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "Kiến trúc Hệ thống: Tách biệt Local Demo & AWS Cloud", "4. KIẾN TRÚC TỔNG THỂ", 5)

    # Left container: Local Demo Environment
    add_card(s5, 0.6, 1.62, 4.3, 4.0, "Môi trường Local Demo (Web)", [
        "• Frontend React 18 + Vite (4 Portal).",
        "• FastAPI Local Runner (:8000) + SQLite local_officehub.db.",
        "• Web KHÔNG gọi Step Functions (chạy Saga mô phỏng cục bộ).",
    ], fill_color=BLUE_LIGHT, border_color=NAVY_MID, title_color=NAVY_MID, body_size=18)

    add_arrow_right(s5, 4.98, 3.50, 0.35, 0.28, SLATE_MUTED)

    # Right container: AWS Cloud (us-east-1) — deployed & verified separately
    add_card(s5, 5.42, 1.62, 3.6, 4.0, "AWS Cloud: Saga & Compute", [
        "• Step Functions: OfficeHub-CheckoutSaga (chạy kiểm chứng riêng).",
        "• 11 AWS Lambda (Python 3.12).",
        "• HTTP API Gateway + SQS DLQ.",
    ], fill_color=FWD_BG, border_color=FWD_GREEN, title_color=FWD_GREEN, body_size=18)

    add_arrow_right(s5, 9.10, 3.50, 0.35, 0.28, AWS_ORANGE)

    add_card(s5, 9.54, 1.62, 3.2, 4.0, "AWS Storage & Events", [
        "• 28 bảng DynamoDB.",
        "• 3 S3 Buckets (64 ảnh WebP).",
        "• EventBridge + SNS.",
        "• Glue + Athena + Secrets.",
    ], fill_color=WHITE, border_color=AWS_ORANGE, title_color=ACCENT_ORANGE, body_size=18)

    add_card(
        s5, 0.6, 5.80, 12.14, 1.12,
        "Phạm vi vận hành thực tế: Local Demo vs. AWS Cloud",
        ["Web demo chạy FastAPI + SQLite local và KHÔNG gọi Step Functions; Step Functions, 11 Lambda, 28 bảng DynamoDB, S3 & EventBridge trên AWS được triển khai và kiểm chứng riêng."],
        fill_color=WHITE, border_color=BORDER_GRAY, title_color=NAVY, body_size=17,
    )
    add_notes(
        s5,
        "LUÔN [55s]: Để minh bạch tuyệt đối, nhóm tách biệt hai môi trường: toàn bộ giao diện Web demo hiện chạy trên FastAPI Local Runner kết hợp SQLite local_officehub.db "
        "và KHÔNG gọi trực tiếp AWS Step Functions khi bấm đặt hàng trên web. Còn cụm tài nguyên Cloud gồm Step Functions OfficeHub-CheckoutSaga, 11 hàm Lambda, 28 bảng DynamoDB, "
        "S3 Media và EventBridge được triển khai và chạy kiểm chứng độc lập trên AWS us-east-1."
    )

    # =========================================================================
    # SLIDE 6: 28 DynamoDB Tables (LUÔN)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "Thiết kế Dữ liệu: 28 Bảng DynamoDB (17 Lõi + 11 Mở rộng)", "5. CƠ SỞ DỮ LIỆU", 6)
    add_card(s6, 0.6, 1.65, 5.9, 2.4, "1. Lõi B2B & Danh mục (6 bảng)", [
        "• Công ty KYB, người dùng, gian hàng và danh mục SKU.",
        "• Bảng giá hợp đồng riêng và yêu cầu báo giá RFQ.",
    ], body_size=18)
    add_card(s6, 6.8, 1.65, 5.9, 2.4, "2. Kho, Đơn hàng & Saga (11 bảng)", [
        "• Tồn kho (version), giữ chỗ (TTL), đơn hàng, thanh toán.",
        "• Nhật ký Saga, Idempotency (TTL), vận đơn, đối soát 5%.",
    ], body_size=18)
    add_card(s6, 0.6, 4.30, 5.9, 2.4, "3. Tài chính, Ví & Khuyến mãi (4 bảng)", [
        "• Ví doanh nghiệp và sổ cái giao dịch ví.",
        "• Voucher sàn/shop và chiến dịch Flash Sale.",
    ], body_size=18)
    add_card(s6, 6.8, 4.30, 5.9, 2.4, "4. Đấu thầu, Tương tác & CDP (7 bảng)", [
        "• Đấu thầu (Tenders, Bids), Chat 2 chiều, Đánh giá & Khiếu nại.",
        "• Theo dõi hành vi CDP Events (tự xóa sau TTL 90 ngày).",
    ], body_size=18)
    add_notes(
        s6,
        "LUÔN [45s]: Về thiết kế dữ liệu, nhóm chuẩn hóa schema gồm 28 bảng DynamoDB chế độ On-Demand PAY_PER_REQUEST, chia thành 4 miền: "
        "17 bảng lõi do phần A thiết kế cho danh mục, kho và Saga; 11 bảng mở rộng do phần B phụ trách cho ví, voucher, flash sale, đấu thầu và dữ liệu CDP có TTL 90 ngày. "
        "Các bảng này đã được tạo trên AWS và ánh xạ tương đương sang LocalSQLiteClient khi chạy local."
    )

    # =========================================================================
    # SLIDE 7: Forward Flow T0 -> T5 (PHÁT)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "Luồng thuận Checkout Saga (T0 → T5)", "6. SAGA FORWARD FLOW", 7)
    fwd_steps = [
        ("T0", "ValidateOrderInput", "Kiểm tra KYB, MOQ,\nShop ACTIVE, Idempotency"),
        ("T1", "CreatePendingOrder", "Tạo đơn hàng\ntrạng thái PENDING"),
        ("T2", "HoldInventoryItems", "Giữ tồn kho bằng\nOptimistic Locking"),
        ("T3", "ProcessPayment", "VietQR / Ví sàn /\nKhóa hạn mức Net-30"),
        ("T4", "CreateShipments", "Tách vận đơn từng Shop\n& gửi chuông thông báo"),
        ("T5", "ConfirmAndNotify", "Chốt CONFIRMED & phát\nsự kiện EventBridge"),
    ]
    for idx, (code, name, desc) in enumerate(fwd_steps):
        row = idx // 3
        col = idx % 3
        x = 0.6 + col * 4.15
        y = 1.75 + row * 2.55
        add_card(s7, x, y, 3.65, 2.15, f"{code}: {name}", [desc], fill_color=FWD_BG, border_color=FWD_GREEN, title_color=FWD_GREEN, body_size=18)
        if col < 2:
            add_arrow_right(s7, x + 3.72, y + 0.90, 0.35, 0.28, FWD_GREEN)
    add_notes(
        s7,
        "PHÁT [35s]: Đây là 6 bước thuận của State Machine OfficeHub-CheckoutSaga. Bắt đầu từ T0 kiểm tra KYB, MOQ và Idempotency; "
        "T1 tạo đơn PENDING; T2 giữ tồn kho bằng Optimistic Locking; T3 xử lý thanh toán hoặc rẽ nhánh chờ VietQR; "
        "T4 tách vận đơn theo từng Shop và T5 chốt CONFIRMED đồng thời phát sự kiện đơn hàng."
    )

    # =========================================================================
    # SLIDE 8: Compensation Flow C3 -> C2 -> C1 (PHÁT)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "Luồng Bù trừ Giao dịch (C3 → C2 → C1)", "7. SAGA COMPENSATION", 8)
    comp_steps = [
        ("C3", "RefundOrUnlockCredit", "Hoàn tiền Ví doanh nghiệp\nhoặc mở khóa công nợ Net-30"),
        ("C2", "ReleaseInventoryHold", "Trả lại available_qty\nvà xóa khóa locked_qty"),
        ("C1", "CancelOrder", "Chuyển đơn về CANCELLED\n& ghi log hoàn tất SagaFailed"),
    ]
    for idx, (code, name, desc) in enumerate(comp_steps):
        x = 0.6 + idx * 4.2
        add_card(s8, x, 1.70, 3.75, 2.25, f"{code}: {name}", [desc], fill_color=COMP_BG, border_color=COMP_RED, title_color=COMP_RED, body_size=18)
        if idx < 2:
            add_arrow_right(s8, x + 3.82, 2.70, 0.32, 0.28, COMP_RED)

    add_card(
        s8, 0.6, 4.25, 12.1, 2.45,
        "Cơ chế Cứu hộ khi Compensation thất bại (MarkManualRecovery → SQS DLQ)",
        [
            "• Nếu bước C2/C3 lỗi sau khi đã Retry, Step Functions rẽ sang MarkManualRecovery.",
            "• Đẩy bản ghi lỗi vào SQS DLQ (officehub-saga-recovery-dlq) để Admin xử lý.",
            "• Khi Buyer tự hủy đơn sau khi đặt: hệ thống cũng kích hoạt chuỗi C3 → C2 → C1.",
        ],
        fill_color=WHITE, border_color=ACCENT_ORANGE, title_color=ACCENT_ORANGE, body_size=18,
    )
    add_notes(
        s8,
        "PHÁT [35s]: Khi bất kỳ bước thuận nào gặp sự cố, Step Functions tự động kích hoạt chuỗi bù trừ ngược từ C3 hoàn tiền ví hoặc mở khóa Net-30, "
        "sang C2 trả lại tồn kho, rồi C1 chuyển đơn về trạng thái CANCELLED. Nếu bản thân bước bù trừ C2 bị lỗi, hệ thống sẽ rẽ sang MarkManualRecovery để đẩy vào SQS DLQ."
    )

    # =========================================================================
    # SLIDE 9: 4 Failure Scenarios (PHÁT)
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(s9, "4 Kịch bản Sự cố & Đường đi Bù trừ Thực tế", "8. XỬ LÝ SỰ CỐ SAGA", 9)
    scenarios = [
        ("Kịch bản 1: Lỗi ở T2 (Hết hàng)", ["T0 → T1 → T2 (OutOfStockError)", "Bù trừ: C1 CancelOrder → SagaFailed"], COMP_RED, WHITE),
        ("Kịch bản 2: Lỗi ở T3 (Thanh toán)", ["T0 → T1 → T2 → T3 (PAYMENT_FAIL)", "Bù trừ: C2 ReleaseHold → C1 → SagaFailed"], COMP_RED, WHITE),
        ("Kịch bản 3: Lỗi ở T4 (Giao vận)", ["T0..T3 OK → T4 (SHIPPING_FAIL)", "Bù trừ: C3 Refund → C2 → C1 → SagaFailed"], COMP_RED, WHITE),
        ("Kịch bản 4: Lỗi ngay tại C2 (DLQ)", ["T3 lỗi → gọi C2 bị lỗi liên tiếp", "Chuyển MarkManualRecovery → SQS DLQ"], COMP_RED, COMP_BG),
    ]
    for i, (stitle, lines, c2, bg_c) in enumerate(scenarios):
        r_idx = i // 2
        c_idx = i % 2
        add_card(s9, 0.6 + c_idx * 6.2, 1.70 + r_idx * 2.55, 5.9, 2.25, stitle, lines, fill_color=bg_c, border_color=c2, title_color=c2, body_size=18)
    add_notes(
        s9,
        "PHÁT [30s]: Nhóm đã kiểm thử đủ 4 kịch bản sự cố trên AWS Step Functions: Kịch bản 1 lỗi hết hàng ở T2 thì bù C1; Kịch bản 2 lỗi thanh toán ở T3 thì bù C2 và C1; "
        "Kịch bản 3 lỗi tạo vận đơn ở T4 thì bù đủ C3, C2, C1; và Kịch bản 4 lỗi ngay trong C2 sẽ kích hoạt MarkManualRecovery đẩy message sang SQS DLQ."
    )

    # =========================================================================
    # SLIDE 10: Step Functions Evidence Part 1 (SUCCEEDED + T2 + T3) (PHÁT)
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(s10, "Minh chứng Step Functions (1/2): Thành công, Lỗi T2 & Lỗi T3", "9. MINH CHỨNG AWS", 10)
    add_image_with_caption(
        s10, imgs.get("sfn_graph"), 0.5, 1.60, 4.0, 4.95,
        "Thành công SUCCEEDED (T0 → T5)",
        "Cần ảnh 06-aws-step-functions-graph.png",
    )
    add_image_with_caption(
        s10, imgs.get("sfn_t2"), 4.66, 1.60, 4.0, 4.95,
        "Kịch bản 1: Lỗi T2 → bù C1",
        "Cần ảnh 17-aws-sfn-fail-t2-out-of-stock.png",
    )
    add_image_with_caption(
        s10, imgs.get("sfn_t3"), 8.82, 1.60, 4.0, 4.95,
        "Kịch bản 2: Lỗi T3 → bù C2 → C1",
        "Cần ảnh 18-aws-sfn-fail-t3-payment.png",
    )
    add_notes(
        s10,
        "PHÁT [25s]: Trên đây là 3 ảnh chụp chạy trực tiếp trên AWS Step Functions Console: hình bên trái là luồng thành công toàn bộ T0 đến T5 màu xanh; "
        "hình giữa là Kịch bản 1 lỗi hết tồn kho ở T2 tự động chuyển sang C1 hủy đơn; hình bên phải là Kịch bản 2 lỗi thanh toán ở T3 lùi về trả kho C2 và hủy đơn C1."
    )

    # =========================================================================
    # SLIDE 11: Step Functions Evidence Part 2 (T4 + C2 DLQ) (PHÁT)
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header(s11, "Minh chứng Step Functions (2/2): Lỗi T4 & Lỗi C2 (SQS DLQ)", "9. MINH CHỨNG AWS", 11)
    add_image_with_caption(
        s11, imgs.get("sfn_t4"), 0.8, 1.60, 5.65, 4.95,
        "Kịch bản 3: Lỗi T4 → bù đủ C3 → C2 → C1",
        "Cần ảnh 19-aws-sfn-fail-t4-shipping.png",
    )
    add_image_with_caption(
        s11, imgs.get("sfn_dlq"), 6.88, 1.60, 5.65, 4.95,
        "Kịch bản 4: Lỗi C2 → MarkManualRecovery (SQS DLQ)",
        "Cần ảnh 20-aws-sfn-fail-dlq.png",
    )
    add_notes(
        s11,
        "PHÁT [25s]: Tiếp theo là Kịch bản 3 bên trái, khi lỗi tạo vận đơn ở T4, đồ thị đi qua cả 3 bước hoàn tiền C3, trả kho C2 và hủy đơn C1. "
        "Còn ở hình bên phải là Kịch bản 4, khi C2 bị lỗi liên tiếp, nhánh chuyển sang MarkManualRecovery màu đỏ để đẩy thông điệp vào SQS DLQ."
    )

    # =========================================================================
    # SLIDE 12: Reliability Mechanisms (LUÔN)
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header(s12, "Độ tin cậy: Idempotency, Optimistic Lock & DLQ", "10. ĐỘ TIN CẬY", 12)
    add_card(s12, 0.6, 1.62, 5.9, 1.55, "Idempotency Key (TTL)", [
        "Chống tạo trùng đơn hoặc trừ tiền 2 lần khi bấm đúp.",
    ], body_size=18)
    add_card(s12, 0.6, 3.35, 5.9, 1.55, "Optimistic Locking (version)", [
        "Ngăn ghi đè tồn kho và công nợ khi nhiều luồng tranh chấp.",
    ], body_size=18)
    add_card(s12, 0.6, 5.08, 5.9, 1.55, "SQS DLQ & EventBridge + SNS", [
        "DLQ lưu lỗi cứu hộ; EventBridge + SNS đồng bộ & cảnh báo.",
    ], body_size=18)
    add_image_with_caption(
        s12, imgs.get("evb_bus"), 6.8, 1.62, 5.9, 4.65,
        "EventBridge Bus officehub-events-dev trên AWS Console (Tuần 4)",
        "Cần ảnh 04-aws-eventbridge-bus.png",
    )
    add_notes(
        s12,
        "LUÔN [45s]: Để bảo đảm độ tin cậy ở mức hệ thống phân tán, nhóm thiết kế Idempotency Key có TTL chống bấm đúp, dùng Optimistic Locking theo trường version để chống âm kho, "
        "và trên AWS đã triển khai SQS DLQ cùng custom Event Bus officehub-events-dev như hình minh họa để sẵn sàng phát sự kiện và cảnh báo qua SNS."
    )

    # =========================================================================
    # SLIDE 13: 4 Independent Portals (LUÔN)
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    add_header(s13, "Kiến trúc 4 Khu vực Portal Độc lập (Cô lập Phiên Đa Tab)", "11. GIAO DIỆN 4 PORTAL", 13)
    add_image_with_caption(
        s13, None, 0.6, 1.60, 5.9, 2.35,
        "1. Trang Khách công khai (Guest) — Chưa đăng nhập",
        "Khung trống: Cần chụp ảnh Trang Khách (/ hoặc /catalog) chưa đăng nhập",
    )
    add_image_with_caption(
        s13, imgs.get("buyer"), 6.8, 1.60, 5.9, 2.35,
        "2. Portal Khách hàng (Buyer) — Đơn hàng & Hóa đơn VAT",
        "Cần chụp ảnh giao diện Buyer Portal",
    )
    add_image_with_caption(
        s13, imgs.get("seller"), 0.6, 4.30, 5.9, 2.35,
        "3. Portal Chủ Shop (Seller) — Quản lý SKU & Tồn kho",
        "Cần chụp ảnh giao diện Seller Portal",
    )
    add_image_with_caption(
        s13, imgs.get("admin"), 6.8, 4.30, 5.9, 2.35,
        "4. Portal Quản trị (Admin) — Kiểm duyệt Shop & Sản phẩm",
        "Cần chụp ảnh giao diện Admin Portal",
    )
    add_notes(
        s13,
        "LUÔN [60s]: Về giao diện web chạy demo trên localhost:3000 kết nối FastAPI + SQLite local, hệ thống chia tách 4 khu vực Portal độc lập gồm Guest, Buyer, Seller và Admin, "
        "sử dụng sessionStorage riêng từng tab để mở song song 3 vai trò mà không bị đè phiên. Trong đó em phụ trách Layout Shell, Portal Khách hàng và Dashboard; "
        "còn Phát phụ trách trang Khách công khai, quản lý SKU/Shop của Seller và màn hình duyệt của Admin."
    )

    # =========================================================================
    # SLIDE 14: Testing & AWS CloudFormation Stack Evidence (LUÔN)
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    add_header(s14, "Kết quả Kiểm thử & Triển khai AWS CloudFormation", "12. KIỂM THỬ & TRIỂN KHAI", 14)
    add_card(
        s14, 0.6, 1.62, 5.9, 5.0,
        "Kiểm thử trên SQLite Local (Verified)",
        [
            "• Unit & Integration (pytest tests/unit/): 86/86 PASSED (SQLite local).",
            "• Playwright E2E 4 Portal (tests/e2e/): 5/5 PASSED (FastAPI + SQLite local).",
            "• Frontend Build (tsc --noEmit && vite build): 0 lỗi (1.641 modules).",
            "• Tranh chấp kho (SQLite local): 20 luồng tranh 5 tồn kho → 0 oversell.",
            "• Flash Sale (SQLite + Memory Cache): 50 luồng tranh 10 suất → 0 oversell.",
        ],
        fill_color=FWD_BG, border_color=FWD_GREEN, title_color=FWD_GREEN, body_size=17,
    )
    add_image_with_caption(
        s14, imgs.get("cfn_stack"), 6.8, 1.62, 5.9, 4.65,
        "CloudFormation Stack OfficeHub-B2B-Dev (CREATE_COMPLETE)",
        "Cần ảnh 01-aws-cloudformation-stack.png",
    )
    add_notes(
        s14,
        "LUÔN [60s]: Về kiểm thử phần mềm, các bộ test chạy trên môi trường SQLite local và Cache trong RAM đều đạt 100%: 86/86 unit và integration tests, "
        "5/5 kịch bản Playwright E2E trên 4 khu vực Portal và build Frontend 0 lỗi. Cả 20 luồng tranh 5 tồn kho lẫn 50 luồng Flash Sale trên SQLite local đều đạt 0 oversell. "
        "Còn về hạ tầng Cloud bên phải, stack CloudFormation OfficeHub-B2B-Dev đã deploy đạt CREATE_COMPLETE trên AWS Academy Learner Lab."
    )

    # =========================================================================
    # SLIDE 15: Team Split, Demo, Limitations & Future Work (LUÔN)
    # =========================================================================
    s15 = prs.slides.add_slide(blank)
    add_header(s15, "Phân công, Demo, Hạn chế & Hướng phát triển", "13. TỔNG KẾT", 15)
    add_card(s15, 0.6, 1.62, 5.9, 2.45, "Phân công Nhóm Serverless", [
        "• Châu Minh Phát (40%): Saga Core, Catalog/Shop CRUD, Frontend Review, Deploy AWS.",
        "• Trần Thanh Luôn (60%): Auth JWT, Ví/VietQR/Hủy Saga, Layout, E2E, IaC.",
    ], body_size=18)
    add_card(s15, 6.8, 1.62, 5.9, 2.45, "Demo Hệ thống & Video", [
        "• Video demo quay luồng 4 Portal Web & AWS Console.",
        "• Lưu trữ tại: v.docs/demo-officehub-b2b-week4.mp4.",
    ], fill_color=BLUE_LIGHT, border_color=NAVY_MID, title_color=NAVY_MID, body_size=18)
    add_card(s15, 0.6, 4.35, 5.9, 2.35, "Hạn chế hiện tại", [
        "• Web chưa nối trực tiếp với Step Functions trên AWS.",
        "• Chưa kiểm thử tranh chấp tồn kho trên DynamoDB thật.",
    ], fill_color=COMP_BG, border_color=ACCENT_ORANGE, title_color=ACCENT_ORANGE, body_size=18)
    add_card(s15, 6.8, 4.35, 5.9, 2.35, "Hướng phát triển", [
        "• Nối API checkout với Step Functions thật & test load trên DynamoDB.",
        "• Tích hợp webhook ngân hàng thật & tự động hóa CI/CD GitHub Actions.",
    ], fill_color=FWD_BG, border_color=FWD_GREEN, title_color=FWD_GREEN, body_size=18)
    add_notes(
        s15,
        "LUÔN [50s]: Tổng kết lại, em phụ trách 60% khối lượng về Auth, Tài chính, Layout, Dashboard, IaC và E2E; Phát phụ trách 40% về Saga Core, Catalog, Duyệt Shop/SKU và Deploy AWS. "
        "Nhóm cũng nhìn nhận thẳng hai hạn chế hiện tại là giao diện web demo chạy local chưa nối trực tiếp với Step Functions trên AWS, và các bài test tranh chấp tồn kho mới chạy trên SQLite local chứ chưa chạy trên DynamoDB thật. "
        "Hướng phát triển tới là nối API checkout với Step Functions thật và kiểm thử chịu tải trực tiếp trên DynamoDB. Nhóm em xin cảm ơn thầy đã lắng nghe ạ."
    )

    OUT_PPTX.parent.mkdir(parents=True, exist_ok=True)
    prs.core_properties.author = "Chau Minh Phat"
    prs.core_properties.last_modified_by = "Chau Minh Phat"
    prs.core_properties.title = "OfficeHub B2B Enterprise - Saga Pattern"
    prs.core_properties.comments = ""
    prs.save(str(OUT_PPTX))
    print(f"Generated {len(prs.slides)} slides at {OUT_PPTX}")


if __name__ == "__main__":
    build_deck()
