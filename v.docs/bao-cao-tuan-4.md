# Báo Cáo Tiến Độ Tuần 4/4 (Báo Cáo Tổng Kết Đồ Án)

- **Đề tài:** Shopping Cart and Payment Using the Saga Pattern with Step Functions (with Transaction Compensation) — *OfficeHub B2B Enterprise*
- **Nhóm:** Serverless
- **Repository GitHub:** https://github.com/TLuon/b2b-ecommerce-aws
- **Nhánh chính (`main`):** https://github.com/TLuon/b2b-ecommerce-aws/tree/main
- **Thư mục minh chứng Tuần 4:** https://github.com/TLuon/b2b-ecommerce-aws/tree/main/evidence/week-4
- **Slide thuyết trình bảo vệ:** [`v.docs/OfficeHub_B2B_Saga_Presentation.pptx`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/v.docs/OfficeHub_B2B_Saga_Presentation.pptx)
- **Video Demo hệ thống (4 Khu vực Web + AWS Console, 06:38):** [`v.docs/demo-officehub-b2b-week4.mp4`](https://github.com/TLuon/b2b-ecommerce-aws/blob/main/v.docs/demo-officehub-b2b-week4.mp4)

---

## 1. Thành viên, Tổng hợp Commit & Phân rã Thời gian làm việc (Tuần 4)

### 1.1 Bảng tổng hợp Commit Tuần 4 & Bổ sung Commit Tuần 3 (theo lưu ý GVHD)

| Thành viên | MSSV | Vai trò & Phạm vi Tuần 4 | Commit Tuần 4 | Bổ sung Commit Evidence Tuần 3 | Tổng giờ Tuần 4 |
|---|---|---|---|---|---|
| **Châu Minh Phát** | 24110294 | Người A (40%) — Deploy CloudFormation `OfficeHub-B2B-Dev` lên AWS Academy Learner Lab, S3 Media (64 ảnh WebP), chụp bằng chứng AWS Console, tổng hợp báo cáo & slide | `20920f2` | `c1766fa`, `0561110` *(21/12)* | **10.5 giờ** |
| **Trần Thanh Luôn** | 24110280 | Người B (60%) — Bộ kiểm thử Playwright E2E phủ đủ 4 khu vực Portal & đa tab, hoàn thiện tài liệu kỹ thuật | `4f9dae0` | — | **11.0 giờ** |

### 1.2 Phân rã giờ làm việc theo từng hạng mục công việc (Tuần 4)

#### Châu Minh Phát (MSSV: 24110294 — Tổng: 10.5 giờ)
| Hạng mục công việc | Chi tiết thực hiện | Thời gian |
|---|---|---|
| **1. Chuyển đổi & Deploy CloudFormation lên AWS Learner Lab** | Viết `aws/cloudformation-learner-lab.yaml` và `aws/scripts/deploy_cloud_stack.py` tương thích `LabRole`; triển khai thành công stack `OfficeHub-B2B-Dev` (`CREATE_COMPLETE`) trên `us-east-1` (`191950884909`). | **3.5 giờ** |
| **2. Đồng bộ Media S3 & Kiểm chứng 28 bảng DynamoDB** | Upload 64 file `.webp` lên `s3://officehub-media-dev-191950884909/uploads/`; kiểm chứng đủ 28 bảng `oh-dev-*`, EventBridge, SNS, Glue/Athena, HTTP API Gateway và lưu log vào `evidence/week-4/`. | **2.5 giờ** |
| **3. Chụp bằng chứng AWS Console & Kiểm thử chung `main`** | Chụp 4 ảnh AWS Management Console (`CloudFormation`, `S3 Media`, `DynamoDB 28 tables`, `EventBridge`); chạy lại `pytest tests/unit/ -q` đạt `86/86 PASSED` sau khi ghép E2E của B. | **2.0 giờ** |
| **4. Hoàn thiện Báo cáo cuối, Slide & Kịch bản Demo** | Tổng hợp báo cáo Tuần 4 (Markdown, DOCX/PDF), thiết kế Slide thuyết trình `OfficeHub_B2B_Saga_Presentation.pptx` và kịch bản quay video demo 4 khu vực + AWS. | **2.5 giờ** |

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
- **Mức độ sử dụng:** Hỗ trợ chuyển đổi template SAM sang CloudFormation tương thích `LabRole` cho AWS Academy Learner Lab, tổng hợp tài liệu & slide thuyết trình cuối kỳ.
- **Prompt đã dùng:** Hỗ trợ viết `aws/cloudformation-learner-lab.yaml` và `aws/scripts/deploy_cloud_stack.py` sử dụng `LabRole` sẵn có để triển khai toàn bộ tài nguyên Cloud trong `aws/template.yaml` mà không làm ảnh hưởng code phần B; hỗ trợ tạo báo cáo Tuần 4 và slide thuyết trình.
- **Nội dung AI tạo ra:**
  - Khung template CloudFormation `OfficeHub-B2B-Dev` (S3, 11 bảng DynamoDB B, EventBridge, SNS, Glue/Athena, 2 Lambda, HTTP API Gateway) và script upload 64 ảnh WebP lên S3.
  - Khung sườn báo cáo tổng kết Tuần 4 và slide PowerPoint `OfficeHub_B2B_Saga_Presentation.pptx`.
- **Phần sinh viên tự sửa / hoàn thiện:**
  - Sinh viên trực tiếp khởi chạy AWS Academy Learner Lab (`191950884909`), kiểm tra `CREATE_COMPLETE` và chụp 4 ảnh bằng chứng thật trên AWS Management Console (`evidence/week-4/`).
  - Tự chạy kiểm thử lại toàn bộ `pytest tests/unit/ -q` (`86/86 PASSED`) sau khi ghép Playwright E2E 4 khu vực (`4f9dae0`) và bổ sung đầy đủ commit còn thiếu từ Tuần 3 (`c1766fa`, `0561110`).

### 4.2 ChatGPT (GPT-5.6 Sol)
- **Mức độ sử dụng:** Hỗ trợ rà soát đối chiếu danh mục yêu cầu của giảng viên cho báo cáo tổng kết cuối kỳ.
- **Prompt đã dùng:** Kiểm tra checklist nộp báo cáo cuối Tuần 4 theo nhận xét của GVHD (bổ sung commit còn thiếu, bằng chứng AWS Console, E2E 4 khu vực, phân rã giờ làm việc).
- **Nội dung AI tạo ra:** Checklist đối soát các hạng mục bắt buộc trước khi nộp báo cáo cuối.
- **Phần sinh viên tự sửa / hoàn thiện:** Tự điền toàn bộ số liệu commit thực tế (`20920f2`, `4f9dae0`, `c1766fa`, `0561110`), số giờ phân rã chi tiết của từng thành viên và kiểm tra link minh chứng trên GitHub.
