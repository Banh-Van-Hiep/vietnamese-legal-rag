# Kế hoạch triển khai — Tuần 12

## 1. Thông tin và mục tiêu

- **Jira:** VLRA-84 — Tích hợp hệ thống, Docker hóa và nghiệm thu sản phẩm.
- **Phụ trách:** Team 3.
- **Nguồn:** nội dung VLRA-84 được cung cấp trong file này; baseline tại [ARCHITECTURE](../../../docs/ARCHITECTURE.md), [CODING_CONVENTIONS](../../../docs/CODING_CONVENTIONS.md), schema tại [contracts](../../../contracts/v0.1/CONTRACT.md).
- **Mục tiêu:** đóng gói hệ thống hiện có, có hướng dẫn chạy một lệnh, OpenAPI, báo cáo cuối kỳ, slide và kịch bản demo. Không thay thuật toán Team 1/2 hoặc đổi public SSE/internal JSON.

## 2. Nhiệm vụ và tiêu chí hoàn thành

| Mã | Nhiệm vụ | Tiêu chí hoàn thành |
| --- | --- | --- |
| **VLRA-84** | Docker hóa React Frontend, Java Backend, Python AI Service và PostgreSQL; tích hợp, thử môi trường sạch; hoàn thiện README, OpenAPI, Final Project Report, slide và điều phối demo end-to-end. | **AC-01:** Docker Compose build và khởi chạy đủ bốn service bằng một lệnh, có healthcheck và phụ thuộc readiness. **AC-02:** Frontend gọi Backend thành công qua cấu hình triển khai. **AC-03:** Backend kết nối AI Service và PostgreSQL, giữ đúng contract. **AC-04:** Luồng hỏi đáp, thiếu căn cứ/lỗi, hội thoại và Citation/Viewer được kiểm trong project/volume thử nghiệm mới, không phụ thuộc JAR/node_modules/venv máy chủ. **AC-05:** README gốc, hướng dẫn vận hành và OpenAPI phản ánh đúng hệ thống. **AC-06:** Có Final Project Report, slide và kịch bản demo hoàn chỉnh, giữ đúng số liệu và giới hạn đã chốt. |

Giữ một nhiệm vụ Jira; các bước triển khai nhỏ nằm trong Spec Kit local, không thêm task con vào bảng tuần.

## 3. Thiết kế và phạm vi triển khai

- Giữ Java 25/Spring Boot 4.1.1/Maven Wrapper, React/TypeScript/Vite và Python AI Service hiện tại.
- Frontend dùng Nginx phục vụ SPA và chuyển tiếp `/api/` tới Java; route hội thoại/Viewer hỗ trợ tải lại, SSE không bị buffering. Chỉ cổng web được mở mặc định trên localhost.
- Java dùng profile `rag`, PostgreSQL qua JDBC và `RAG_BASE_URL=http://ai:8001`; secrets LLM chỉ cấp cho AI Service lúc chạy, không đóng vào image/Frontend.
- AI chạy một process/worker, giữ một query chạy và bốn query chờ; timeout AI45s < Java50s < FE60s. Không tự tăng worker/replica để vượt giới hạn.
- Cấu hình live mặc định **BM25-only** theo bàn giao Team 2: index dựng trong RAM từ corpus, không cần Qdrant, Dense hoặc BGE. Không gọi chế độ này là Hybrid/Rerank.
- Nếu chọn Hybrid sau này: dùng index/manifest cùng snapshot do Team 1 bàn giao, ghi rõ Qdrant local persistent hoặc server và volume/cache tương ứng. Không tự dựng/fix snapshot hoặc tải model lớn để khép task này.
- Cấu hình mock riêng dùng API Team 2 có sẵn, được ghi nhãn rõ; phục vụ kiểm đóng gói/môi trường sạch khi không có key hoặc provider quá tải. Không đổi mock thành bằng chứng chất lượng RAG thật.

## 4. Thành phần dự kiến tác động và kiểm chứng

| Phần | Vị trí | Kiểm chứng |
| --- | --- | --- |
| Compose/images/config | `docker-compose.yml`, `.dockerignore`, `team3_fullstack/backend/Dockerfile`, `team3_fullstack/frontend/Dockerfile`, `team3_fullstack/deploy/`, `configs/compose.env.example` | Compose config; build từ source; startup/readiness; secrets không vào build context; volume DB giữ dữ liệu qua restart |
| API và giao tiếp | `docs/team3_fullstack/openapi.json`, `team3_fullstack/tests/` | Schema/examples, SSE framing/terminal, FE→BE→AI/DB, lỗi và Viewer |
| Vận hành và bàn giao | `README.md`, `docs/team3_fullstack/deployment-guide.md`, `final-project-report.md`, slide và kịch bản demo cùng thư mục | Lệnh chạy/dừng/reset có phạm vi rõ, đúng nguồn raw data; phân biệt live/mock và phần chưa kiểm chứng |

Không tự đánh dấu hoàn thành chỉ vì Compose parse hoặc image build được. Phải ghi kết quả thực chạy của từng AC; thiếu Docker, lỗi tải dependency, provider hoặc bàn giao Hybrid thì ghi đúng giới hạn trong hồ sơ local.

## 5. Phụ thuộc và quyết định đã có

- **VLRA-82 / Team 1:** corpus, Article Store, registry/index snapshot; giữ nguyên dữ liệu và ownership.
- **VLRA-83 / Team 2:** entry point, dependency, biến môi trường và phần AI/RAG cho báo cáo/slide/demo; ưu tiên tái sử dụng bàn giao, ghi revision nguồn nếu chưa merge.
- **VLRA-80:** đã chấp nhận có giới hạn free trial, không yêu cầu chạy lại bài50request.
- **VLRA-81/G5:** đã chấp nhận nghiệm thu kỹ thuật có giới hạn cho demo, không xác nhận pháp lý. Test Set draft và citation tự động không được mô tả thành dữ liệu đã duyệt chuyên môn.
- Không tự commit/push, phát hành cloud hoặc đổi nhánh tích hợp chung. Spec Kit và validation chi tiết lưu local theo [quy trình Team 3](../README.md).

## 6. Kết quả thực hiện

Nhánh `feature/team3/haunx-week12` từ `develop` tại `fbdbe7d`. Phạm vi của haunx: Docker và tài liệu; slide chưa làm.
Chạy ngày 01/12/2026 trên máy Windows clone sạch (không cài Java, Node, Python trên máy), Docker Desktop,
live BM25-only + Gemini `gemini-3.5-flash-lite`, source `9126167`. Bằng chứng JSON của `check_stack.py` nằm ở
`.local/vlra84/` trên máy chạy (Git bỏ qua).

| AC | Kết quả | Bằng chứng / ghi chú |
| --- | --- | --- |
| AC-01 | **Đạt** | `docker compose up -d --build` build 3 image từ source (175 s) và kéo `postgres:16-alpine`; `db`, `ai`, `backend` healthy theo thứ tự `depends_on`, `web` chạy sau `backend` healthy |
| AC-02 | **Đạt** | Qua cổng web: SPA 200, tải lại `/c/:id` trả `index.html`, `/api/v1/health` 200 qua Nginx |
| AC-03 | **Đạt** | Câu trong phạm vi: `meta` → `delta` → `complete`, `answered`, 2 citation (Điều 47 Khoản 2 Luật 59/2020 và VBHN 67), 2,8 s; `meta` tới sau 0,1 s nên SSE không bị buffer |
| AC-04 | **Đạt một phần** | Đạt: hội thoại lưu PostgreSQL (2 message), Viewer mở Điều 47 (3.020 ký tự), tài liệu không tồn tại → 404 `DOCUMENT_NOT_FOUND`, câu ngoài phạm vi → `insufficient_context`, AI dừng → SSE `error` `SERVICE_UNAVAILABLE` `retryable=true`; tải lại `/c/4` trên trình duyệt hiện lại hội thoại từ PostgreSQL. Chưa ghi nhận: giữ dữ liệu qua `docker compose down`/`up` |
| AC-05 | **Đã viết** | Mục Docker trong `README.md`; `docs/team3_fullstack/deployment-guide.md`; `docs/team3_fullstack/openapi.json` sinh từ `contracts/v0.1`, test `team3_fullstack/tests/test_deploy_config.py` kiểm khớp contract và controller (10 test pass) |
| AC-06 | **Một phần** | Có `final-project-report.md` (gồm G5/VLRA-81) và `demo-script.md`; **chưa có slide** |

Lỗi phát hiện khi chạy:

- **Giao diện (đã sửa, `2f40f45`):** nhãn ẩn `sr-only` của link "Nguồn chính thức" được định vị theo `<body>`, làm trang
  dài 1.654 px trên viewport 682 px và cả ứng dụng cuộn lên. Đã thêm `relative` cho link và một test. Sau `docker compose up -d --build web`, trang
  `/c/4` (20 link nguồn) cao đúng 682 px bằng viewport; CI `verify` (gồm `npm test`) đạt trên commit merge PR #81 `98e0c99`.
- **Dữ liệu (Team 1 đã sửa ở PR #82, 05/12/2026):** `source_url` của Luật 59/2020 (`luat-59-2020-qh14-v1`, 218/635 Điều) dùng link vbpl.vn kiểu cũ
  `vbpq-toanvan.aspx?ItemID=142881`, nay chỉ mở trang chủ. Link mới của cùng văn bản:
  `https://vbpl.vn/van-ban/chi-tiet/luat-doanh-nghiep-so-59-2020-qh14--142881`. Sửa cần sinh lại `chunks.jsonl`,
  `articles.jsonl`, manifest và kiểm lại snapshot `2026-11-27-01`; Team 3 không tự đổi nguồn. Kiểm ngày 07/12/2026
  trên `develop` `b025ad5`: 18.669 Điều của Article Store không còn link `vbpq-toanvan.aspx`, Luật 59/2020 trỏ link mới.

Thay đổi sau lượt chạy (PR #84, 06/12/2026): image `ai` nay chứa corpus gộp 1.008 văn bản (62.958 chunk), AI mất
khoảng 4 phút dựng index BM25 khi khởi động; Team 1 đã đổi `start_period` của `ai` thành 600 s. Kết quả AC-01..04 ở
trên là trên corpus chính 8 văn bản; cần chạy lại `docker compose up -d --build` và `check_stack.py` với corpus gộp.

Còn mở: chạy lại AC-01..04 với corpus gộp, AC-04 (giữ dữ liệu qua `down`/`up`), slide (AC-06), xác nhận của người
phụ trách VLRA-84 trước khi đóng ticket.
