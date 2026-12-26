# Báo Cáo Tiến Độ Tuần 4/4 (Báo Cáo Tổng Kết Đồ Án)

- **Đề tài:** Shopping Cart and Payment Using the Saga Pattern with Step Functions (with Transaction Compensation) — *OfficeHub B2B Enterprise*
- **Nhóm:** Serverless
- **Repository GitHub:** https://github.com/TLuon/b2b-ecommerce-aws
- **Nhánh chính (`main`):** https://github.com/TLuon/b2b-ecommerce-aws/tree/main
- **Thư mục minh chứng Tuần 4:** https://github.com/TLuon/b2b-ecommerce-aws/tree/main/evidence/week-4
- **Slide thuyết trình bảo vệ (15 slides):** [`docs/slides/OfficeHub-Saga.pptx`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/docs/slides/OfficeHub-Saga.pptx)
- **Video Demo hệ thống (4 Khu vực Web + AWS Console, 05:58):** [`v.docs/demo-officehub-b2b-week4.mp4`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/v.docs/demo-officehub-b2b-week4.mp4)

---

## 1. Thành viên, Tổng hợp Commit & Phân rã Thời gian làm việc (Tuần 4)

### 1.1 Bảng tổng hợp Commit Tuần 4 & Bổ sung Commit Tuần 3 (theo lưu ý GVHD)

| Thành viên | MSSV | Vai trò & Phạm vi Tuần 4 | Commit Tuần 4 | Bổ sung Commit Evidence Tuần 3 | Tổng giờ Tuần 4 |
|---|---|---|---|---|---|
| **Châu Minh Phát** | 24110294 | Người A (40%) — Deploy CloudFormation `OfficeHub-B2B-Dev`, S3 Media & 40 ảnh sản phẩm thực tế `.webp`, chụp bằng chứng Console, Video Demo, Slide 15 trang & Báo cáo cuối | `20920f2`, `f45a76a`, `b707b5c`, `ca73637`, `9acb1d8` | `c1766fa`, `0561110` *(21/12)* | **12.5 giờ** |
| **Trần Thanh Luôn** | 24110280 | Người B (60%) — Bộ kiểm thử Playwright E2E phủ đủ 4 khu vực Portal & đa tab, hoàn thiện tài liệu kỹ thuật | `4f9dae0` | — | **11.0 giờ** |

### 1.2 Phân rã giờ làm việc theo từng hạng mục công việc (Tuần 4)

#### Châu Minh Phát (MSSV: 24110294 — Tổng: 12.5 giờ)
| Hạng mục công việc | Chi tiết thực hiện | Thời gian |
|---|---|---|
| **1. Chuyển đổi & Deploy CloudFormation lên AWS Learner Lab** | Viết `aws/cloudformation-learner-lab.yaml` và `aws/scripts/deploy_cloud_stack.py` tương thích `LabRole`; triển khai thành công stack `OfficeHub-B2B-Dev` (`CREATE_COMPLETE`) trên `us-east-1`. | **3.5 giờ** |
| **2. Đồng bộ Media S3 & Bộ 40 ảnh sản phẩm thực tế** | Upload 64 file `.webp` lên S3 Media Bucket; thay thế bộ 40 ảnh `.webp` chụp thực tế cho 10 SKU (`A4-DD70`, `PEN-TL027`, `CHAIR-ERGO`, ...) và lưu log `evidence/week-4/`. | **3.5 giờ** |
| **3. Chụp bằng chứng AWS Console & Kiểm thử chung `main`** | Chụp 4 ảnh AWS Management Console (`CloudFormation`, `S3 Media`, `DynamoDB 28 tables`, `EventBridge`); chạy lại `pytest tests/unit/ -q` đạt `86/86 PASSED` sau khi ghép E2E của B. | **2.0 giờ** |
| **4. Hoàn thiện Báo cáo cuối, Slide 15 trang & Video Demo** | Soạn báo cáo Tuần 4 (`bao-cao-tuan-4.md`, DOCX/PDF), thiết kế Slide `docs/slides/OfficeHub-Saga.pptx` (kèm script `generate_slides.py`, che thông tin nhạy cảm, Speaker Notes 40%/60%) và quay video demo `05:58`. | **3.5 giờ** |

#### Trần Thanh Luôn (MSSV: 24110280 — Tổng: 11.0 giờ)
| Hạng mục công việc | Chi tiết thực hiện | Thời gian |
|---|---|---|
| **1. Thiết lập Playwright E2E Runner (`tests/e2e/conftest.py`)** | Cấu hình Headless Chromium tự kiểm tra/khởi chạy server `:8000` & `:3000`, reset dữ liệu demo trước mỗi ca test và kiểm tra 0 lỗi HTTP `5xx` / JS exception. | **2.5 giờ** |
| **2. Viết 5 kịch bản E2E 4 khu vực (`test_4_portals_e2e.py`)** | Kiểm thử trọn vẹn Guest, Buyer Portal, Seller Portal, Admin Portal và Cross-Portal Multi-Tab (`sessionStorage` isolation) đạt `5/5 PASSED` (`132.47s`). | **5.5 giờ** |
| **3. Lưu log E2E & Rà soát tài liệu tổng kết** | Ghi nhận log thực tế tại `evidence/week-4/e2e-4-portals-week4.txt`, viết `tests/e2e/README.md` và rà soát toàn bộ tài liệu kỹ thuật cuối kỳ. | **3.0 giờ** |

---

## 2. Kết quả thực hiện Tuần 4 & Tổng kết 4 Tuần Đồ án

### 2.1 Triển khai CloudFormation Stack `OfficeHub-B2B-Dev` trên AWS Academy Learner Lab
- **Account / Region:** `191950884909` (`us-east-1`), trạng thái `CREATE_COMPLETE`.
- **Tài nguyên Cloud đã triển khai thực tế:**
  - **28 bảng Amazon DynamoDB (`oh-dev-*`):** 17 bảng lõi Saga/Marketplace (Phần A) + 11 bảng nghiệp vụ mở rộng (Phần B).
  - **3 Amazon S3 Buckets:** `officehub-media-dev-191950884909` (64 ảnh WebP), `officehub-datalake-dev-191950884909`, `officehub-athena-results-dev-191950884909`.
  - **AWS Step Functions & 11 Lambda Functions (`Python 3.12`):** State Machine `OfficeHub-CheckoutSaga` (6 bước thuận `T0–T5`, 3 bước bù trừ `C3–C1`, 2 SQS DLQ) + 2 Lambda mới (`oh-dev-eventbridge-handler`, `oh-dev-uploads-presigner`).
  - **Event-Driven & Analytics:** EventBridge Bus `officehub-events-dev` + Rule `oh-dev-order-confirmed-rule`, SNS Topic `officehub-alerts-dev`, Secrets Manager `officehub/dev/vietqr-webhook-secret`, Glue DB `officehub_datalake_dev`, Athena WorkGroup `officehub-workgroup-dev`, HTTP API Gateway `https://zhxq5lzwsd.execute-api.us-east-1.amazonaws.com`.

### 2.2 Kiểm thử E2E 4 khu vực & Toàn hệ thống trên nhánh `main` (`4f9dae0`)
- **Playwright E2E 4 khu vực (`pytest tests/e2e/ -v`):** **`5/5 PASSED`** (`132.47s`) — kiểm chứng liên thông Guest → Buyer → Seller → Admin và cô lập phiên đa tab.
- **Unit & Integration Tests (`pytest tests/unit/ -q`):** **`86/86 PASSED`**.
- **Frontend Production Build (`tsc --noEmit && vite build`):** **`0` lỗi**.

### 2.3 Tổng kết 4 tuần thực hiện
| Tuần | Mục tiêu chính | Kết quả đạt được |
|---|---|---|
| **Tuần 1** | Thiết kế kiến trúc Serverless, 12+ bảng DynamoDB, State Machine 6 bước thuận / 3 bước bù | Đã duyệt |
| **Tuần 2** | Ghép nhánh A+B về `main`, chạy thực tế 4 kịch bản sự cố Saga & SQS DLQ trên AWS | Đã duyệt (`66/66` tests) |
| **Tuần 3** | Tách 4 khu vực Portal độc lập (40% A / 60% B), Auth JWT, Media WebP, Hủy đơn Saga | Đã duyệt (`86/86` tests) |
| **Tuần 4** | Deploy `OfficeHub-B2B-Dev` lên AWS Learner Lab, Playwright E2E 4 khu vực, Slide & Tổng kết | Hoàn thành (`5/5` E2E, `28` bảng DDB, Stack `CREATE_COMPLETE`) |

---

## 3. Minh chứng trực quan (Evidence Week 4)

Toàn bộ ảnh AWS Console & log kiểm thử lưu tại [`evidence/week-4/`](https://github.com/TLuon/b2b-ecommerce-aws/tree/main/evidence/week-4):

- **CloudFormation Stack `OfficeHub-B2B-Dev` (`CREATE_COMPLETE` & Outputs):**
  ![AWS CloudFormation Stack](https://raw.githubusercontent.com/TLuon/b2b-ecommerce-aws/main/evidence/week-4/01-aws-cloudformation-stack.png)
- **Amazon S3 Media Bucket `officehub-media-dev-191950884909/uploads/` (64 WebP assets):**
  ![AWS S3 Media Bucket](https://raw.githubusercontent.com/TLuon/b2b-ecommerce-aws/main/evidence/week-4/02-aws-s3-media-bucket.png)
- **Amazon DynamoDB — Đầy đủ 28 bảng `oh-dev-*`:**
  ![AWS DynamoDB 28 Tables](https://raw.githubusercontent.com/TLuon/b2b-ecommerce-aws/main/evidence/week-4/03-aws-dynamodb-28-tables.png)
- **Amazon EventBridge Bus `officehub-events-dev`:**
  ![AWS EventBridge Bus](https://raw.githubusercontent.com/TLuon/b2b-ecommerce-aws/main/evidence/week-4/04-aws-eventbridge-bus.png)

- Log chi tiết: [`aws-stack-outputs-week4.txt`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/evidence/week-4/aws-stack-outputs-week4.txt) | [`aws-dynamodb-tables-week4.txt`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/evidence/week-4/aws-dynamodb-tables-week4.txt) | [`e2e-4-portals-week4.txt`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/evidence/week-4/e2e-4-portals-week4.txt)

---

## 4. Khai báo công cụ AI (Viết trực tiếp trong báo cáo)

### 4.1 Google Antigravity (Gemini 4 Neon / Gemini 4 Hydrogen)
- **Mức độ sử dụng:** Hỗ trợ hướng dẫn các bước triển khai CloudFormation tương thích `LabRole` trên AWS Academy Learner Lab và gợi ý khung tài liệu, slide tổng kết cuối kỳ.
- **Prompt đã dùng:** Hướng dẫn quy trình triển khai `aws/template.yaml` lên AWS Academy Learner Lab với giới hạn quyền IAM `LabRole`, hướng dẫn rà soát lỗi thiếu quyền khi tạo stack và gợi ý khung báo cáo Tuần 4.
- **Nội dung AI tạo ra:**
  - Hướng dẫn từng bước chuẩn bị file CloudFormation dùng `LabRole`, cách đóng gói mã nguồn Lambda/media lên S3 và kiểm tra trạng thái stack trên AWS Console.
  - Gợi ý khung sườn báo cáo tổng kết Tuần 4 và bố cục slide thuyết trình `docs/slides/OfficeHub-Saga.pptx`.
- **Phần sinh viên tự sửa / hoàn thiện:**
  - Sinh viên tự cấu hình thông số Learner Lab (`191950884909`), trực tiếp chạy triển khai stack `OfficeHub-B2B-Dev` (`CREATE_COMPLETE`), upload 64 ảnh WebP lên S3 và tự chụp 4 ảnh bằng chứng trên AWS Console (`evidence/week-4/`).
  - Tự hoàn thiện bộ 40 ảnh sản phẩm thực tế, quay video demo (`05:58`), chạy lại `pytest tests/unit/ -q` (`86/86 PASSED`) sau khi ghép Playwright E2E (`4f9dae0`) và cập nhật đầy đủ commit (`20920f2`, `f45a76a`, `b707b5c`, `ca73637`, `9acb1d8`, `7e31eb9`, `c1766fa`, `0561110`).

### 4.2 ChatGPT (GPT-5.6 Sol)
- **Mức độ sử dụng:** Hỗ trợ rà soát đối chiếu danh mục yêu cầu của giảng viên cho báo cáo tổng kết cuối kỳ.
- **Prompt đã dùng:** Kiểm tra checklist nộp báo cáo cuối Tuần 4 theo nhận xét của GVHD (bổ sung commit còn thiếu, bằng chứng AWS Console, E2E 4 khu vực, phân rã giờ làm việc).
- **Nội dung AI tạo ra:** Checklist đối soát các hạng mục bắt buộc trước khi nộp báo cáo cuối.
- **Phần sinh viên tự sửa / hoàn thiện:** Tự điền toàn bộ số liệu commit thực tế (`20920f2`, `4f9dae0`, `c1766fa`, `0561110`), số giờ phân rã chi tiết của từng thành viên và kiểm tra link minh chứng trên GitHub.
