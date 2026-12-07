# Hướng dẫn triển khai bằng Docker Compose (VLRA-84)

**Loại:** hướng dẫn vận hành Team 3. **Đối chiếu source:** `develop` tại `b025ad5` (06/12/2026).
Chạy toàn hệ thống trên một máy bằng một lệnh, không cần cài Java, Node hay Python trên máy chủ.

## 1. Thành phần

```text
Trình duyệt ── http://localhost:8088 ──> web (Nginx + React build)
                                           │  /api/  (REST + SSE, không buffering)
                                           ▼
                                        backend (Java 25, Spring Boot, profile rag)
                                           │ JDBC                 │ HTTP nội bộ
                                           ▼                      ▼
                                        db (PostgreSQL 16)     ai (FastAPI Team 2, BM25-only + LLM)
```

| Service | Image / nguồn | Cổng | Healthcheck |
| --- | --- | --- | --- |
| `web` | `team3_fullstack/frontend/Dockerfile` + `team3_fullstack/deploy/nginx.conf` | `127.0.0.1:8088` → 80 (duy nhất được mở) | `GET /` |
| `backend` | `team3_fullstack/backend/Dockerfile` | 8080, chỉ trong mạng Compose | `GET /api/v1/health` |
| `ai` | `team2_rag/Dockerfile` (bàn giao Team 2) | 8001, chỉ trong mạng Compose | `GET /internal/v1/ready` |
| `db` | `postgres:16-alpine`, volume `pgdata` | 5432, chỉ trong mạng Compose | `pg_isready` |

Thứ tự khởi động: `db` và `ai` healthy → `backend` healthy → `web`. Image `ai` chứa corpus gộp
`data/corpus/processed/` (1.008 văn bản, 62.958 đoạn); khi khởi động AI dựng index BM25 trong RAM từ các đoạn còn
hiệu lực (bỏ 3.442 đoạn của văn bản đã hết hiệu lực toàn bộ), mất khoảng 4 phút trên CPU 4 nhân theo bàn giao
Team 2. Compose cho `ai` tối đa 600 s để healthy; trong lúc đó `backend` và `web` chưa chạy.

Chế độ live là **BM25-only + LLM** theo [bàn giao Team 2](../team2_rag/ai-service-handoff.md); không phải Hybrid
hay Rerank. AI giữ **một worker, một replica** (1 lượt chạy + tối đa 4 lượt chờ, [ADR 0004](../decisions/0004-single-llm-slot.md));
không tăng `--workers` hoặc scale service `ai`.

## 2. Yêu cầu

- Docker Desktop (Windows/macOS) hoặc Docker Engine + Compose v2.24 trở lên.
- Lần build đầu cần mạng để tải image nền, thư viện Maven, npm và pip (khoảng 5–15 phút).
- API key của LLM (mặc định Gemini) cho chế độ live. Chế độ mock không cần key.

## 3. Chạy live

```powershell
copy configs\compose.env.example .env      # macOS/Linux: cp configs/compose.env.example .env
# Mở .env, điền GEMINI_API_KEY (và LLM_MODEL nếu khác). Không commit file này.
docker compose up -d --build
docker compose ps                          # chờ cả 4 service "healthy"
```

Mở <http://localhost:8088>. Kiểm tra nhanh toàn luồng (qua đúng cổng web như trình duyệt):

```powershell
python team3_fullstack/deploy/check_stack.py            # hỏi đáp, thiếu căn cứ, hội thoại, Viewer
python team3_fullstack/deploy/check_stack.py --outage   # thêm: tắt ai để kiểm lỗi SERVICE_UNAVAILABLE rồi bật lại
```

Script chỉ dùng thư viện chuẩn Python, ghi bằng chứng vào `.local/vlra84/` (Git bỏ qua).
Máy không cài Python thì chạy script trong image `ai` (PowerShell, từ gốc repo):

```powershell
docker run --rm --network legal-rag_default -v "${PWD}:/repo" -w /repo legal-rag-ai python team3_fullstack/deploy/check_stack.py --base http://web
docker compose stop ai
docker run --rm --network legal-rag_default -v "${PWD}:/repo" -w /repo legal-rag-ai python team3_fullstack/deploy/check_stack.py --base http://web --ai-down-only
docker compose start ai
```

`.env` ở gốc repo được truyền **chỉ cho service `ai`**; Java, PostgreSQL và image web không nhận key.
Biến cho Compose (`WEB_PORT`, `POSTGRES_PASSWORD`, `CORPUS_SNAPSHOT`) xem trong
[compose.env.example](../../configs/compose.env.example).

## 3a. Tài khoản người dùng

Từ ADR 0006, web yêu cầu đăng nhập: người dùng tự tạo tài khoản bằng email + mật khẩu ở `/register`, và chỉ thấy
hội thoại của mình. Không cần cấu hình gì thêm; tùy chọn trong `.env`:

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `CHAT_PER_MINUTE` | 10 | Số câu hỏi tối đa mỗi phút của một tài khoản (quá thì 429 `RATE_LIMITED`) |
| `AUTH_SESSION_DAYS` | 7 | Thời gian sống của phiên đăng nhập |
| `AUTH_COOKIE_SECURE` | auto | `auto`: cookie `Secure` khi truy cập qua HTTPS; `true`/`false` để ép |

Compose chuyển ba biến này cho riêng service `backend`. `check_stack.py` tạo hai tài khoản thử dạng
`check-…@example.invalid` mỗi lần chạy.

Lần đầu chạy bản có tài khoản trên một volume `pgdata` cũ, Java **xóa các hội thoại tạo trước đó** (chúng không thuộc
tài khoản nào).

## 3b. Chia sẻ tạm cho người khác (Cloudflare Tunnel)

Web chỉ mở trên `127.0.0.1`. Để người khác vào được trong lúc demo mà không mở cổng router:

```powershell
winget install --id Cloudflare.cloudflared
cloudflared tunnel --url http://localhost:8088
```

Lệnh in ra một link `https://<tên-ngẫu-nhiên>.trycloudflare.com`; ai có link sẽ thấy trang đăng nhập. Máy chạy Docker
phải bật và giữ cửa sổ này mở; mỗi lần chạy lại ra link mới. Nginx giữ header `X-Forwarded-Proto: https` từ tunnel nên
cookie phiên có cờ `Secure`. Sức chứa vẫn là 1 câu chạy + 4 câu chờ cho toàn hệ thống (ADR 0004).

## 4. Chạy mock (không cần key)

Dùng HTTP mock của Team 2 thay pipeline thật, để kiểm đóng gói và nối dây FE → Java → AI → DB.
**Không dùng kết quả mock làm bằng chứng chất lượng RAG.** Giao diện hiện nhãn "Dữ liệu thử nghiệm".

```powershell
docker compose -f docker-compose.yml -f docker-compose.mock.yml up -d --build
```

Quay lại live: chạy lại `docker compose up -d --build` (không kèm file mock) để build lại image web không có nhãn.

## 5. Vận hành

| Việc | Lệnh |
| --- | --- |
| Xem trạng thái | `docker compose ps` |
| Xem log một service | `docker compose logs -f backend` (hoặc `ai`, `web`, `db`) |
| Dừng, giữ dữ liệu hội thoại | `docker compose down` |
| Khởi động lại sau khi sửa code | `docker compose up -d --build` |
| Xóa toàn bộ hội thoại (reset DB) | `docker compose down -v` — xóa volume `legal-rag_pgdata`, không hoàn tác được |

Volume `pgdata` giữ hội thoại qua các lần `down`/`up`. Bảng được tạo bằng `CREATE TABLE IF NOT EXISTS`
khi Java khởi động. `POSTGRES_PASSWORD` chỉ có hiệu lực lần đầu tạo volume; đổi mật khẩu thì phải reset DB.

## 6. Timeout và cấu hình đã chốt

| Chặng | Giá trị | Nơi cấu hình |
| --- | --- | --- |
| AI deadline (gồm thời gian chờ hàng) | 45 s | `team2_rag/api/app.py` |
| Java → AI query | 50 s | `app.rag.timeout-ms` |
| Java → AI tra Điều luật | 10 s | `app.rag.article-timeout-ms` |
| Frontend chờ câu trả lời / Viewer | 60 s / 15 s | `src/api/` |
| Nginx đọc từ Java | 90 s (Java gửi heartbeat mỗi 10 s) | `team3_fullstack/deploy/nginx.conf` |

Frontend gọi API cùng origin (`VITE_API_URL` rỗng), nên không cần CORS cho trình duyệt; Compose vẫn đặt
`CORS_ALLOWED_ORIGINS` là origin của cổng web. Java chạy trong container với múi giờ UTC; thời gian public
là UTC theo [API public](public-api-specification.md).

## 7. Sự cố thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `docker compose ps` báo `ai` "health: starting" vài phút | AI đang dựng index BM25 cho 62.958 đoạn | Chờ tối đa 10 phút; `docker compose logs -f ai` để theo dõi. Nếu container bị dừng giữa chừng, tăng bộ nhớ cho Docker Desktop (Settings → Resources) |
| `ai` không healthy, log báo thiếu provider/model/key | `.env` chưa có hoặc thiếu `LLM_PROVIDER`, `LLM_MODEL`, key | Điền `.env`, `docker compose up -d ai` |
| Câu hỏi trả "Dịch vụ tạm thời không sẵn sàng" | Provider lỗi/quá hạn mức, hoặc hàng chờ AI đầy (1 chạy + 4 chờ) | Xem `docker compose logs ai`; thử lại sau |
| Cổng 8088 bị chiếm | Ứng dụng khác dùng cổng | Đặt `WEB_PORT=8090` trong `.env`, chạy lại |
| `backend` không healthy, lỗi kết nối DB | `db` chưa sẵn sàng hoặc sai `POSTGRES_PASSWORD` so với volume cũ | `docker compose logs db`; nếu đổi mật khẩu thì reset DB (mục 5) |
| Build web lỗi `npm ci` | Mạng/npm registry | Build lại; kiểm tra proxy của Docker Desktop |

## 8. Ngoài phạm vi

- Hybrid + Rerank trong container: cần index snapshot `2026-12-06-02` của Team 1 (GitHub Release, khoảng 1 GB), Qdrant và model cache
  (xem [bàn giao Team 2](../team2_rag/ai-service-handoff.md#dữ-liệu-và-volume)); chưa đóng gói ở đây.
- HTTPS trực tiếp (ngoài Cloudflare Tunnel), xác minh email, quên mật khẩu, triển khai cloud và nhiều replica.
