# 07 — Dữ liệu mẫu (Seed Data)

Toàn bộ dữ liệu dưới đây là giả lập phục vụ kịch bản thử nghiệm và đồ án.

---

## 1. Ba Shop chính trên sàn

| shopId | Tên shop | MST | Hoa hồng | Trạng thái | Kho hàng |
|---|---|---|---|---|---|
| `SHOP-ANPHAT` | An Phát Paper & Stationery | 0300000001 | 5% | `ACTIVE` | `WH-HCM` |
| `SHOP-MINHLONG` | Minh Long Printing Supplies | 0300000002 | 5% | `ACTIVE` | `WH-HCM` |
| `SHOP-HOANGGIA` | Hoàng Gia Office & Safety | 0300000003 | 6% | `ACTIVE` | `WH-HCM`, `WH-HN` |

Shop thứ 4 kiểm thử: `SHOP-TEST-SUSPENDED` (trạng thái `SUSPENDED`) để kiểm tra FR-11 (SKU bị ẩn và chặn giỏ hàng).

---

## 2. Danh mục 10 Sản phẩm chính của 3 Shop

### 2.1 SHOP-ANPHAT (Văn phòng phẩm)
| skuCode | Tên sản phẩm | Đơn vị | MOQ | Bội số | Giá gốc | VAT | Bậc thang chiết khấu | Tồn kho |
|---|---|---|---|---|---|---|---|---|
| `A4-DD70` | Giấy A4 Double A 70gsm (5 ram/thùng) | Thùng | 5 | 1 | 330.000 | 10% | 10–49: −5% (313.500)<br/>50–199: −12% (290.400)<br/>≥200: −18% (270.600) | 500 |
| `PEN-TL027` | Bút bi Thiên Long TL-027 (20 cây/hộp) | Hộp | 10 | 1 | 48.000 | 10% | 10–49: −5% (45.600)<br/>≥50: −10% (43.200) | 1.000 |
| `FILE-BIA7` | Bìa còng 7cm chuyên dụng | Cái | 20 | 10 | 32.000 | 10% | 20–99: −5% (30.400)<br/>≥100: −10% (28.800) | 800 |
| `CLIP-32` | Kẹp bướm 32mm (12 cái/hộp) | Hộp | 12 | 1 | 28.000 | 10% | ≥50: −5% (26.600) | 600 |

### 2.2 SHOP-MINHLONG (In ấn & Máy móc)
| skuCode | Tên sản phẩm | Đơn vị | MOQ | Bội số | Giá gốc | VAT | Bậc thang chiết khấu | Tồn kho |
|---|---|---|---|---|---|---|---|---|
| `TONER-HP78A` | Hộp mực in HP 78A chính hãng | Hộp | 2 | 1 | 1.250.000 | 10% | ≥10: −3% (1.212.500) | **5** (dùng cho kịch bản 4 tranh chấp) |
| `INK-CAN325` | Hộp mực in Canon 325 | Hộp | 2 | 1 | 1.100.000 | 10% | ≥10: −3% (1.067.000) | 30 |
| `PRN-HP404DN` | Máy in HP LaserJet Pro M404dn | Cái | 1 | 1 | 9.800.000 | 10% | Không chiết khấu bậc | 15 |

### 2.3 SHOP-HOANGGIA (Nội thất & Bảo hộ)
| skuCode | Tên sản phẩm | Đơn vị | MOQ | Bội số | Giá gốc | VAT | Bậc thang chiết khấu | Tồn kho |
|---|---|---|---|---|---|---|---|---|
| `CHAIR-ERGO` | Ghế công thái học Ergonomic X1 | Cái | 3 | 1 | 2.900.000 | 10% | ≥10: −4% (2.784.000) | 60 |
| `HELMET-SAFE` | Mũ bảo hộ lao động tiêu chuẩn | Cái | 20 | 10 | 85.000 | 10% | 20–99: −5% (80.750)<br/>≥100: −10% (76.500) | 400 |
| `GLOVE-PU` | Găng tay phủ PU (12 đôi/hộp) | Hộp | 5 | 1 | 190.000 | 10% | ≥20: −5% (180.500) | 200 |

---

## 3. Cấu hình Cổng thanh toán VietQR

```json
{
  "bankId": "vietcombank",
  "bankName": "Ngân hàng TMCP Ngoại thương Việt Nam (Vietcombank)",
  "accountNo": "9344566957",
  "accountName": "SAN TMDT OFFICEHUB B2B",
  "template": "compact2",
  "qrEndpoint": "https://img.vietqr.io/image"
}
```

---

## 4. Công ty mua hàng & Người dùng

| companyId | Tên doanh nghiệp | MST | KYB | Hạn mức Net-30 | User test | Vai trò | Hạn mức duyệt PR |
|---|---|---|---|---|---|---|---|
| `COMP-001` | Công ty TNHH Phần mềm Sao Việt | 0312345678 | `VERIFIED` | 200.000.000 đ | `u-sv-req` | `REQUESTER` | 5.000.000 đ |
| | | | | | `u-sv-appr` | `APPROVER` | Không giới hạn |
| | | | | | `u-sv-acc` | `ACCOUNTANT` | Kế toán xem công nợ |
| | | | | | `u-sv-admin` | `COMP_ADMIN` | Quản trị viên công ty |
| `COMP-002` | Công ty CP Xây dựng Bình Minh | 0398765432 | `VERIFIED` | 0 đ (quét VietQR) | `u-bm-req` | `REQUESTER` | 20.000.000 đ |
| `COMP-003` | Công ty Thương mại Tân Phát | 0311122233 | `PENDING_KYB` | 0 đ | `u-tp-admin` | `COMP_ADMIN` | Bị chặn đặt hàng |
| `PLATFORM` | Sàn OfficeHub (Sở hữu 3 shop) | 0399999999 | `VERIFIED` | | `u-ap-owner` | `SHOP_OWNER` | Shop An Phát |
| | | | | | `u-ml-owner` | `SHOP_OWNER` | Shop Minh Long |
| | | | | | `u-hg-owner` | `SHOP_OWNER` | Shop Hoàng Gia |
| | | | | | `u-platform` | `PLATFORM_ADMIN`| Quản trị toàn sàn |

---

## 5. Dữ liệu Đề xuất AI & Combo Liên Shop (Cross-Shop Bundles)

| Mã Combo | Tên Combo gợi ý | SKU thành phần | Shop liên kết | Chiết khấu Combo |
|---|---|---|---|---|
| `COMBO-PRINT-SETUP` | Trọn bộ giải pháp in ấn văn phòng | `PRN-HP404DN` (1 cái)<br/>`TONER-HP78A` (2 hộp)<br/>`A4-DD70` (5 thùng) | `SHOP-MINHLONG`<br/>`SHOP-ANPHAT` | Giảm thêm 3% tổng tiền hàng |
| `COMBO-NEW-STAFF` | Gói trang bị chỗ ngồi làm việc | `CHAIR-ERGO` (1 cái)<br/>`PEN-TL027` (1 hộp)<br/>`FILE-BIA7` (2 cái) | `SHOP-HOANGGIA`<br/>`SHOP-ANPHAT` | Tặng kèm hộp kẹp bướm `CLIP-32` |
| `COMBO-WAREHOUSE` | Gói an toàn kho vận | `HELMET-SAFE` (20 cái)<br/>`GLOVE-PU` (5 hộp) | `SHOP-HOANGGIA` | Chiết khấu 5% |

---

## 6. Mẫu dữ liệu Hậu mãi (Review & Support Tickets)

### 6.1 Đánh giá sản phẩm mẫu (`Product_Reviews`)
- **Review 1**: SKU `A4-DD70`, `rating = 5`, `comment: "Giấy Double A dày dặn, in 2 mặt không hề bị kẹt giấy, shop An Phát giao hàng rất nhanh."` (từ `COMP-001`).
- **Review 2**: SKU `CHAIR-ERGO`, `rating = 5`, `comment: "Ghế ngồi êm, tựa lưng đỡ cột sống tốt, lắp ráp tiện lợi."` (từ `COMP-002`).

### 6.2 Ticket khiếu nại mẫu (`Support_Tickets`)
- `ticketId`: `TCK-2026-0001`
- `orderId`: `O-20261129-0001`
- `shopId`: `SHOP-HOANGGIA`
- `companyId`: `COMP-001`
- `type`: `DISPUTE_COMPLAINT`
- `description`: "Giao thiếu 2 cái kẹp bướm và 1 hộp găng tay bị rách vỏ hộp."
- `status`: `OPEN` $\rightarrow$ Cửa hàng Hoàng Gia vào giải trình: "Sẵn sàng gửi bù ngay trong ngày hôm nay." $\rightarrow$ Admin duyệt `RESOLVED`.

---

## 7. Dữ liệu Khuyến mãi & Vouchers

### 7.1 Voucher Sàn (`Platform_Vouchers`)
| Mã voucher | Loại giảm giá | Giá trị giảm | Đơn tối thiểu | Giảm tối đa | Trạng thái |
|---|---|---|---|---|---|
| `OFFICEHUB10` | `PERCENT` | 10% | 5.000.000 đ | 500.000 đ | `ACTIVE` |
| `FREESHIP50` | `FIXED_AMOUNT` | 50.000 đ | 1.000.000 đ | 50.000 đ | `ACTIVE` |

### 7.2 Voucher Cửa hàng (`Shop_Vouchers`)
| shopId | Mã voucher | Loại giảm | Giá trị | Đơn tối thiểu | Trạng thái |
|---|---|---|---|---|---|
| `SHOP-ANPHAT` | `ANPHAT50K` | `FIXED_AMOUNT` | 50.000 đ | 1.500.000 đ | `ACTIVE` |
| `SHOP-MINHLONG` | `MINHLONG100K` | `FIXED_AMOUNT` | 100.000 đ | 3.000.000 đ | `ACTIVE` |
| `SHOP-HOANGGIA` | `HOANGGIA5P` | `PERCENT` | 5% | 10.000.000 đ | `ACTIVE` |

---

## 8. Dữ liệu Gói thầu B2B (`B2B_Tenders`)

- **Tender ID**: `TND-2026-001`
- **Người mở thầu**: `COMP-001` (Công ty TNHH Phần mềm Sao Việt)
- **Tiêu đề**: "Cung cấp 300 ghế công thái học Ergonomic cho dự án mở rộng văn phòng Q1"
- **Ngân sách tối đa**: 800.000.000 đ
- **Hạn nộp thầu**: 2026-12-25
- **Trạng thái**: `OPEN_BIDDING`
- **Hồ sơ chào thầu đã nộp**:
  - `SHOP-HOANGGIA`: Chào giá 720.000.000 đ (2.400.000 đ/ghế), bảo hành 36 tháng, giao trong 10 ngày.

---

## 9. Dữ liệu Ví Điện Tử Sàn (`Customer_Wallets`)

| companyId | Số dư khả dụng (VNĐ) | Điểm tích lũy (Points) | Hạng thành viên |
|---|---|---|---|
| `COMP-001` | 5.000.000 đ | 1.500 | `GOLD` (Được chiết khấu tự động thêm 1.5%) |
| `COMP-002` | 1.200.000 đ | 450 | `SILVER` |
| `COMP-003` | 0 đ | 0 | `STANDARD` |

---

## 10. Dữ liệu Tin Nhắn In-App Chat Mẫu (`Chat_Messages`)

- **Cuộc hội thoại**: `CONV#COMP-001#SHOP-ANPHAT`
  - `BUYER`: *"Shop ơi, giấy Double A 70gsm đợt này thùng 5 ram bên mình còn sẵn 100 thùng không?"*
  - `SHOP`: *"Dạ kho HCM hiện sẵn 500 thùng ạ, công ty mình đặt trong sáng nay thì bên em giao luôn trong chiều nhé!"*
